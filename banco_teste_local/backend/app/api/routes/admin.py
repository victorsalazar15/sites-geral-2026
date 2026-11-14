import secrets
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.templating import templates
from app.models.account import Account
from app.models.user import User
from app.services.admin_service import AccountNotFoundError, InvalidAdjustmentError, adjust_balance, list_accounts
from app.services.password_reset_service import trigger_password_reset
from app.services.subadmin_service import UsernameAlreadyExistsError, create_sub_admin, list_sub_admins_with_stats

router = APIRouter(prefix="/admin", tags=["admin"])
security = HTTPBasic()


def require_admin(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    valid_username = secrets.compare_digest(credentials.username, settings.admin_username)
    valid_password = secrets.compare_digest(credentials.password, settings.admin_password)
    if not (valid_username and valid_password):
        raise HTTPException(
            status_code=401,
            detail="Credenciais de admin inválidas",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


@router.get("")
def admin_dashboard(
    request: Request,
    message: str | None = None,
    error: str | None = None,
    reset_link: str | None = None,
    reset_link_email_sent: str | None = None,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    accounts = list_accounts(db)
    return templates.TemplateResponse(
        request,
        "admin_dashboard.html",
        {
            "accounts": accounts,
            "message": message,
            "error": error,
            "reset_link": reset_link,
            "reset_link_email_sent": bool(reset_link_email_sent),
        },
    )


@router.post("/accounts/{account_number}/adjust")
def admin_adjust_balance(
    account_number: str,
    amount: str = Form(...),
    reason: str = Form(""),
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    try:
        parsed_amount = Decimal(amount)
    except InvalidOperation:
        return RedirectResponse(url="/admin?error=Valor inválido", status_code=303)

    try:
        adjust_balance(db, account_number, parsed_amount, reason)
    except AccountNotFoundError as exc:
        return RedirectResponse(url=f"/admin?error={exc}", status_code=303)
    except InvalidAdjustmentError as exc:
        return RedirectResponse(url=f"/admin?error={exc}", status_code=303)

    return RedirectResponse(url="/admin?message=Saldo ajustado com sucesso", status_code=303)


@router.post("/accounts/{account_number}/reset-password")
def admin_reset_password(
    account_number: str,
    db: Session = Depends(get_db),
    admin_username: str = Depends(require_admin),
):
    account = db.query(Account).filter(Account.account_number == account_number).first()
    if account is None:
        return RedirectResponse(url=f"/admin?error=Conta {account_number} não encontrada", status_code=303)

    user = db.query(User).filter(User.id == account.user_id).first()
    reset_link, email_sent = trigger_password_reset(db, user, issued_by=admin_username)
    query = f"reset_link={quote(reset_link, safe='')}"
    if email_sent:
        query += "&reset_link_email_sent=1"
    return RedirectResponse(url=f"/admin?{query}", status_code=303)


@router.get("/subadmins")
def admin_subadmins(
    request: Request,
    message: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    sub_admins = list_sub_admins_with_stats(db)
    return templates.TemplateResponse(
        request,
        "admin_subadmins.html",
        {
            "sub_admins": sub_admins,
            "message": message,
            "error": error,
            "public_web_base_url": settings.public_web_base_url,
        },
    )


@router.post("/subadmins")
def admin_create_subadmin(
    username: str = Form(...),
    password: str = Form(...),
    name: str = Form(...),
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    try:
        create_sub_admin(db, username=username, password=password, name=name)
    except UsernameAlreadyExistsError as exc:
        return RedirectResponse(url=f"/admin/subadmins?error={exc}", status_code=303)

    return RedirectResponse(url="/admin/subadmins?message=Sub-administrador criado com sucesso", status_code=303)

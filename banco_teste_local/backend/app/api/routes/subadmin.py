from decimal import Decimal, InvalidOperation
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import verify_password
from app.core.templating import templates
from app.models.sub_admin import SubAdmin
from app.models.user import User
from app.services.admin_service import (
    AccountNotFoundError,
    InvalidAdjustmentError,
    adjust_balance,
    get_account_owned_by_sub_admin,
    list_accounts,
)
from app.services.password_reset_service import trigger_password_reset

router = APIRouter(prefix="/subadmin", tags=["subadmin"])
security = HTTPBasic()


def require_sub_admin(
    credentials: HTTPBasicCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> SubAdmin:
    sub_admin = (
        db.query(SubAdmin)
        .filter(SubAdmin.username == credentials.username, SubAdmin.is_active.is_(True))
        .first()
    )
    if sub_admin is None or not verify_password(credentials.password, sub_admin.hashed_password):
        raise HTTPException(
            status_code=401,
            detail="Credenciais inválidas",
            headers={"WWW-Authenticate": "Basic"},
        )
    return sub_admin


@router.get("")
def subadmin_dashboard(
    request: Request,
    message: str | None = None,
    error: str | None = None,
    reset_link: str | None = None,
    reset_link_email_sent: str | None = None,
    db: Session = Depends(get_db),
    sub_admin: SubAdmin = Depends(require_sub_admin),
):
    accounts = list_accounts(db, referred_by_sub_admin_id=sub_admin.id)
    return templates.TemplateResponse(
        request,
        "subadmin_dashboard.html",
        {
            "sub_admin": sub_admin,
            "accounts": accounts,
            "message": message,
            "error": error,
            "reset_link": reset_link,
            "reset_link_email_sent": bool(reset_link_email_sent),
            "public_web_base_url": settings.public_web_base_url,
        },
    )


@router.post("/accounts/{account_number}/adjust")
def subadmin_adjust_balance(
    account_number: str,
    amount: str = Form(...),
    reason: str = Form(""),
    db: Session = Depends(get_db),
    sub_admin: SubAdmin = Depends(require_sub_admin),
):
    try:
        get_account_owned_by_sub_admin(db, account_number, sub_admin.id)
    except AccountNotFoundError as exc:
        return RedirectResponse(url=f"/subadmin?error={exc}", status_code=303)

    try:
        parsed_amount = Decimal(amount)
    except InvalidOperation:
        return RedirectResponse(url="/subadmin?error=Valor inválido", status_code=303)

    try:
        adjust_balance(db, account_number, parsed_amount, reason)
    except AccountNotFoundError as exc:
        return RedirectResponse(url=f"/subadmin?error={exc}", status_code=303)
    except InvalidAdjustmentError as exc:
        return RedirectResponse(url=f"/subadmin?error={exc}", status_code=303)

    return RedirectResponse(url="/subadmin?message=Saldo ajustado com sucesso", status_code=303)


@router.post("/accounts/{account_number}/reset-password")
def subadmin_reset_password(
    account_number: str,
    db: Session = Depends(get_db),
    sub_admin: SubAdmin = Depends(require_sub_admin),
):
    try:
        account = get_account_owned_by_sub_admin(db, account_number, sub_admin.id)
    except AccountNotFoundError as exc:
        return RedirectResponse(url=f"/subadmin?error={exc}", status_code=303)

    user = db.query(User).filter(User.id == account.user_id).first()
    reset_link, email_sent = trigger_password_reset(db, user, issued_by=sub_admin.username)
    query = f"reset_link={quote(reset_link, safe='')}"
    if email_sent:
        query += "&reset_link_email_sent=1"
    return RedirectResponse(url=f"/subadmin?{query}", status_code=303)

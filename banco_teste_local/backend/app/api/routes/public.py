from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.templating import templates
from app.services.password_reset_service import InvalidResetTokenError, redeem_reset_token
from app.services.registration_service import EmailAlreadyRegisteredError, register_new_user

router = APIRouter(tags=["public"])


@router.get("/")
def landing(request: Request):
    return templates.TemplateResponse(request, "landing.html", {})


@router.get("/cadastro")
def register_page(request: Request, ref: str | None = None):
    return templates.TemplateResponse(request, "register.html", {"ref": ref or "", "error": None})


@router.post("/cadastro")
def register_submit(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    password_confirm: str = Form(...),
    ref: str = Form(""),
    db: Session = Depends(get_db),
):
    if password != password_confirm:
        return templates.TemplateResponse(
            request, "register.html", {"ref": ref, "error": "As senhas não conferem"}
        )

    try:
        register_new_user(db, name, email, password, ref or None)
    except EmailAlreadyRegisteredError as exc:
        return templates.TemplateResponse(request, "register.html", {"ref": ref, "error": str(exc)})

    return templates.TemplateResponse(request, "register_success.html", {})


@router.get("/redefinir-senha")
def reset_password_page(request: Request, token: str | None = None):
    return templates.TemplateResponse(request, "reset_password.html", {"token": token or "", "error": None})


@router.post("/redefinir-senha")
def reset_password_submit(
    request: Request,
    token: str = Form(...),
    password: str = Form(...),
    password_confirm: str = Form(...),
    db: Session = Depends(get_db),
):
    if password != password_confirm:
        return templates.TemplateResponse(
            request, "reset_password.html", {"token": token, "error": "As senhas não conferem"}
        )
    if len(password) < 6:
        return templates.TemplateResponse(
            request, "reset_password.html", {"token": token, "error": "A senha deve ter pelo menos 6 caracteres"}
        )

    try:
        redeem_reset_token(db, token, password)
    except InvalidResetTokenError as exc:
        return templates.TemplateResponse(request, "reset_password.html", {"token": token, "error": str(exc)})

    return templates.TemplateResponse(request, "reset_password_success.html", {})

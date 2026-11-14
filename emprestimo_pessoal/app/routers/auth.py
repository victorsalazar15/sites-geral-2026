from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import templates
from app.models import Usuario
from app.security import verificar_senha

router = APIRouter(tags=["autenticacao"])


@router.get("/login")
def form_login(request: Request):
    if request.session.get("usuario_id"):
        return RedirectResponse("/painel", status_code=303)
    return templates.TemplateResponse(request=request, name="login.html", context={})


@router.post("/login")
def efetuar_login(
    request: Request,
    email: str = Form(...),
    senha: str = Form(...),
    db: Session = Depends(get_db),
):
    usuario = db.scalar(select(Usuario).where(Usuario.email == email.strip().lower()))
    if usuario is None or not usuario.ativo or not verificar_senha(senha, usuario.senha_hash):
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"erro": "E-mail ou senha invalidos.", "email": email},
            status_code=401,
        )

    request.session.clear()
    request.session["usuario_id"] = usuario.id
    return RedirectResponse("/painel", status_code=303)


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)

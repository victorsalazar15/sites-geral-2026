from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from fastapi import Depends, HTTPException, Request, status
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Usuario

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def filtro_moeda(valor) -> str:
    """Formata um numero no padrao brasileiro: 1.234,56"""
    if valor is None:
        valor = 0
    inteiro = f"{Decimal(valor):,.2f}"
    return inteiro.replace(",", "X").replace(".", ",").replace("X", ".")


def filtro_data(valor) -> str:
    if isinstance(valor, (date, datetime)):
        return valor.strftime("%d/%m/%Y")
    return "-" if valor is None else str(valor)


def filtro_taxa(valor) -> str:
    if valor is None:
        return "0"
    texto = f"{Decimal(valor):.4f}".rstrip("0").rstrip(".")
    return (texto or "0").replace(".", ",")


templates.env.filters["moeda"] = filtro_moeda
templates.env.filters["data"] = filtro_data
templates.env.filters["taxa"] = filtro_taxa
templates.env.globals["hoje"] = date.today


class RedirecionarParaLogin(HTTPException):
    """Sinaliza que a rota do painel exige sessao de operador."""

    def __init__(self) -> None:
        super().__init__(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessao expirada")


class RedirecionarParaConta(HTTPException):
    """Sinaliza que a rota do portal exige sessao de cliente."""

    def __init__(self, destino: str = "") -> None:
        super().__init__(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessao expirada")
        self.destino = destino


def usuario_atual(request: Request, db: Session = Depends(get_db)) -> Usuario:
    usuario_id = request.session.get("usuario_id")
    if not usuario_id:
        raise RedirecionarParaLogin()

    usuario = db.get(Usuario, usuario_id)
    if usuario is None or not usuario.ativo:
        request.session.pop("usuario_id", None)
        raise RedirecionarParaLogin()
    return usuario


def cliente_atual(request: Request, db: Session = Depends(get_db)):
    """Cliente logado no portal. A sessao do portal e separada da do painel."""
    from app.models import Cliente

    cliente_id = request.session.get("cliente_id")
    if not cliente_id:
        raise RedirecionarParaConta(request.url.path)

    cliente = db.get(Cliente, cliente_id)
    if cliente is None or not cliente.tem_acesso:
        request.session.pop("cliente_id", None)
        raise RedirecionarParaConta(request.url.path)
    return cliente


def flash(request: Request, mensagem: str, categoria: str = "sucesso") -> None:
    request.session.setdefault("_flash", []).append({"texto": mensagem, "categoria": categoria})


def consumir_flash(request: Request) -> list[dict]:
    mensagens = request.session.pop("_flash", [])
    return mensagens


def _contadores_menu() -> dict:
    """Numeros exibidos no menu lateral. Sessao propria e curta."""
    from sqlalchemy import func, select

    from app.database import SessionLocal
    from app.models import Saque, Solicitacao, StatusSaque, StatusSolicitacao

    with SessionLocal() as db:
        propostas = db.scalar(
            select(func.count(Solicitacao.id)).where(Solicitacao.status == StatusSolicitacao.NOVA)
        )
        saques = db.scalar(
            select(func.count(Saque.id)).where(Saque.status == StatusSaque.SOLICITADO)
        )
    return {"propostas_novas": propostas or 0, "saques_pendentes": saques or 0}


def render(
    request: Request,
    template: str,
    *,
    usuario: Usuario | None = None,
    secao: str = "",
    **contexto,
):
    """Renderiza um template ja com o contexto comum do layout."""
    contadores = _contadores_menu() if usuario else {"propostas_novas": 0, "saques_pendentes": 0}
    return templates.TemplateResponse(
        request=request,
        name=template,
        context={
            "usuario": usuario,
            "secao": secao,
            "mensagens": consumir_flash(request),
            **contadores,
            **contexto,
        },
    )


def render_conta(request: Request, template: str, *, cliente=None, secao: str = "", **contexto):
    """Renderiza uma tela do portal do cliente."""
    from app.config import settings

    return templates.TemplateResponse(
        request=request,
        name=template,
        context={
            "cliente": cliente,
            "secao": secao,
            "mensagens": consumir_flash(request),
            "empresa": {
                "nome": settings.empresa_nome,
                "slogan": settings.empresa_slogan,
                "telefone": settings.empresa_telefone,
                "whatsapp": settings.empresa_whatsapp,
                "email": settings.empresa_email,
            },
            **contexto,
        },
    )

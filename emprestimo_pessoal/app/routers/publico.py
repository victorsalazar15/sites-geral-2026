"""Rotas publicas: landing page.

A solicitacao de credito nao acontece mais por formulario anonimo. O visitante
simula aqui e segue para criar a conta, e a proposta e enviada de dentro do
portal, ja vinculada ao cadastro.
"""

from decimal import Decimal

from fastapi import APIRouter, Request

from app.config import settings
from app.dependencies import templates

router = APIRouter(tags=["publico"])

FINALIDADES = [
    "Quitar dividas",
    "Reforma ou construcao",
    "Capital de giro",
    "Saude",
    "Educacao",
    "Veiculo",
    "Emergencia",
    "Outro",
]


def empresa_contexto() -> dict:
    return {
        "nome": settings.empresa_nome,
        "slogan": settings.empresa_slogan,
        "telefone": settings.empresa_telefone,
        "whatsapp": settings.empresa_whatsapp,
        "email": settings.empresa_email,
        "taxa": Decimal(str(settings.taxa_padrao)),
        "valor_min": settings.valor_minimo,
        "valor_max": settings.valor_maximo,
        "parcelas_max": settings.parcelas_maximo,
    }


def _valor_inicial() -> int:
    """Posicao inicial do slider: um valor redondo no meio da faixa."""
    meio = (settings.valor_minimo + settings.valor_maximo) // 2
    return max(settings.valor_minimo, (meio // 500) * 500)


@router.get("/")
def landing(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="publico/landing.html",
        context={
            "empresa": empresa_contexto(),
            "valor_inicial": _valor_inicial(),
            "logado": bool(request.session.get("cliente_id")),
        },
    )

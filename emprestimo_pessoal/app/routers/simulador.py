from datetime import date
from decimal import Decimal, InvalidOperation

from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, Depends, Request

from app.dependencies import render, usuario_atual
from app.models import SistemaAmortizacao, Usuario
from app.services.amortizacao import gerar_tabela, resumo_tabela

router = APIRouter(tags=["simulador"])


@router.get("/simulador")
def simulador(
    request: Request,
    valor: str = "10000",
    taxa: str = "2",
    parcelas: int = 12,
    sistema: str = "price",
    inicio: str = "",
    usuario: Usuario = Depends(usuario_atual),
):
    primeiro_vencimento = date.today() + relativedelta(months=1)
    if inicio:
        try:
            primeiro_vencimento = date.fromisoformat(inicio)
        except ValueError:
            pass

    contexto = {
        "valor": valor,
        "taxa": taxa,
        "parcelas": parcelas,
        "sistema": sistema,
        "inicio": primeiro_vencimento.isoformat(),
    }

    try:
        linhas = gerar_tabela(
            principal=Decimal(str(valor).replace(",", ".")),
            taxa_percentual_mensal=Decimal(str(taxa).replace(",", ".")),
            num_parcelas=parcelas,
            primeiro_vencimento=primeiro_vencimento,
            sistema=SistemaAmortizacao(sistema if sistema in ("price", "sac") else "price"),
        )
    except (ValueError, InvalidOperation) as exc:
        return render(
            request, "simulador.html", usuario=usuario, secao="simulador",
            linhas=None, erro=str(exc), **contexto,
        )

    return render(
        request, "simulador.html", usuario=usuario, secao="simulador",
        linhas=linhas, resumo=resumo_tabela(linhas), **contexto,
    )

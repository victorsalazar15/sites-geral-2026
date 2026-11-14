"""Calculo de tabelas de amortizacao (Price e SAC)."""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from dateutil.relativedelta import relativedelta

from app.models.emprestimo import SistemaAmortizacao

CENTAVO = Decimal("0.01")


def _q(valor: Decimal) -> Decimal:
    """Arredonda para duas casas decimais."""
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


@dataclass
class LinhaAmortizacao:
    numero: int
    vencimento: date
    valor_previsto: Decimal
    valor_juros: Decimal
    valor_amortizacao: Decimal
    saldo_devedor: Decimal


def calcular_parcela_price(principal: Decimal, taxa_mensal: Decimal, num_parcelas: int) -> Decimal:
    """Valor da prestacao fixa no sistema Price (taxa em decimal, ex: 0.02 = 2%)."""
    if num_parcelas <= 0:
        raise ValueError("O numero de parcelas deve ser maior que zero.")
    if taxa_mensal == 0:
        return _q(principal / num_parcelas)
    fator = (Decimal(1) + taxa_mensal) ** num_parcelas
    return _q(principal * taxa_mensal * fator / (fator - Decimal(1)))


def gerar_tabela(
    principal: Decimal,
    taxa_percentual_mensal: Decimal,
    num_parcelas: int,
    primeiro_vencimento: date,
    sistema: SistemaAmortizacao = SistemaAmortizacao.PRICE,
) -> list[LinhaAmortizacao]:
    """Gera a tabela de amortizacao completa.

    A taxa entra em percentual ao mes (ex: 2.5 para 2,5% a.m.). A ultima parcela
    absorve as diferencas de arredondamento para que o saldo feche exatamente em zero.
    """
    if principal <= 0:
        raise ValueError("O valor principal deve ser maior que zero.")
    if num_parcelas <= 0:
        raise ValueError("O numero de parcelas deve ser maior que zero.")
    if taxa_percentual_mensal < 0:
        raise ValueError("A taxa de juros nao pode ser negativa.")

    taxa = Decimal(taxa_percentual_mensal) / Decimal(100)
    principal = _q(Decimal(principal))
    saldo = principal

    if sistema == SistemaAmortizacao.PRICE:
        prestacao = calcular_parcela_price(principal, taxa, num_parcelas)
        amortizacao_base = None
    else:
        prestacao = None
        amortizacao_base = _q(principal / num_parcelas)

    linhas: list[LinhaAmortizacao] = []
    for numero in range(1, num_parcelas + 1):
        juros = _q(saldo * taxa)
        ultima = numero == num_parcelas

        if ultima:
            amortizacao = saldo
        elif sistema == SistemaAmortizacao.PRICE:
            amortizacao = _q(prestacao - juros)
        else:
            amortizacao = amortizacao_base

        # Protege contra amortizacao negativa (taxa alta demais para o prazo).
        if amortizacao < 0:
            raise ValueError(
                "A taxa de juros e alta demais para esse prazo: a divida nunca seria quitada."
            )
        if amortizacao > saldo:
            amortizacao = saldo

        valor_previsto = _q(amortizacao + juros)
        saldo = _q(saldo - amortizacao)

        linhas.append(
            LinhaAmortizacao(
                numero=numero,
                vencimento=primeiro_vencimento + relativedelta(months=numero - 1),
                valor_previsto=valor_previsto,
                valor_juros=juros,
                valor_amortizacao=amortizacao,
                saldo_devedor=saldo,
            )
        )

    return linhas


def resumo_tabela(linhas: list[LinhaAmortizacao]) -> dict[str, Decimal]:
    total = sum((linha.valor_previsto for linha in linhas), Decimal("0.00"))
    juros = sum((linha.valor_juros for linha in linhas), Decimal("0.00"))
    return {
        "total_previsto": _q(total),
        "total_juros": _q(juros),
        "primeira_parcela": linhas[0].valor_previsto if linhas else Decimal("0.00"),
        "ultima_parcela": linhas[-1].valor_previsto if linhas else Decimal("0.00"),
    }

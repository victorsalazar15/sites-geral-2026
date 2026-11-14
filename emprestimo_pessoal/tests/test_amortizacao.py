"""Testes da tabela de amortizacao. Execute com: python -m pytest"""

from datetime import date
from decimal import Decimal

from app.models import SistemaAmortizacao
from app.services.amortizacao import calcular_parcela_price, gerar_tabela


def test_price_parcela_fixa():
    linhas = gerar_tabela(Decimal("10000"), Decimal("2"), 12, date(2026, 1, 10))
    # Todas as parcelas iguais, exceto a ultima que absorve o arredondamento.
    valores = {linha.valor_previsto for linha in linhas[:-1]}
    assert len(valores) == 1
    assert linhas[-1].saldo_devedor == Decimal("0.00")
    assert abs(linhas[-1].valor_previsto - linhas[0].valor_previsto) < Decimal("0.10")


def test_price_valor_conhecido():
    # 10.000 em 12x a 2% a.m. -> 945,60 por parcela
    assert calcular_parcela_price(Decimal("10000"), Decimal("0.02"), 12) == Decimal("945.60")


def test_sac_amortizacao_constante():
    linhas = gerar_tabela(
        Decimal("12000"), Decimal("1.5"), 12, date(2026, 1, 10), SistemaAmortizacao.SAC
    )
    assert all(linha.valor_amortizacao == Decimal("1000.00") for linha in linhas)
    # Parcelas decrescentes.
    assert linhas[0].valor_previsto > linhas[-1].valor_previsto
    assert linhas[-1].saldo_devedor == Decimal("0.00")


def test_sem_juros():
    linhas = gerar_tabela(Decimal("1200"), Decimal("0"), 12, date(2026, 1, 10))
    assert all(linha.valor_previsto == Decimal("100.00") for linha in linhas)
    assert all(linha.valor_juros == Decimal("0.00") for linha in linhas)


def test_soma_amortizacoes_fecha_principal():
    for sistema in (SistemaAmortizacao.PRICE, SistemaAmortizacao.SAC):
        linhas = gerar_tabela(Decimal("7777.77"), Decimal("3.25"), 17, date(2026, 3, 5), sistema)
        total = sum(linha.valor_amortizacao for linha in linhas)
        assert total == Decimal("7777.77")


def test_vencimentos_mensais():
    linhas = gerar_tabela(Decimal("1000"), Decimal("1"), 3, date(2026, 1, 31))
    assert [linha.vencimento for linha in linhas] == [
        date(2026, 1, 31),
        date(2026, 2, 28),
        date(2026, 3, 31),
    ]

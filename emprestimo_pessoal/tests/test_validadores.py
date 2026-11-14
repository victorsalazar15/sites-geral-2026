"""Testes de validacao e formatacao. Execute com: python -m pytest"""

from datetime import date
from decimal import Decimal

import pytest

from app.services.validadores import (
    cpf_valido,
    formatar_cpf,
    formatar_telefone,
    idade_em_anos,
    parse_data_br,
    parse_valor_br,
    telefone_valido,
)


def test_cpf_valido():
    assert cpf_valido("245.789.310-05")
    assert cpf_valido("24578931005")


def test_cpf_invalido():
    assert not cpf_valido("111.111.111-11")  # todos iguais
    assert not cpf_valido("245.789.310-06")  # digito errado
    assert not cpf_valido("123")
    assert not cpf_valido("")


def test_formatar_cpf():
    assert formatar_cpf("24578931005") == "245.789.310-05"


def test_telefone():
    assert telefone_valido("(11) 97777-1234")
    assert telefone_valido("1133334444")
    assert not telefone_valido("1199")
    assert formatar_telefone("11977771234") == "(11) 97777-1234"
    assert formatar_telefone("1133334444") == "(11) 3333-4444"


def test_parse_data_br():
    assert parse_data_br("10/05/1990") == date(1990, 5, 10)
    assert parse_data_br("10051990") == date(1990, 5, 10)
    assert parse_data_br("1990-05-10") == date(1990, 5, 10)
    assert parse_data_br("") is None
    assert parse_data_br("   ") is None


def test_parse_data_br_invalida():
    with pytest.raises(ValueError):
        parse_data_br("32/01/2000")
    with pytest.raises(ValueError):
        parse_data_br("10/05/90")


def test_parse_valor_br():
    assert parse_valor_br("1.234,56") == Decimal("1234.56")
    assert parse_valor_br("1234.56") == Decimal("1234.56")
    assert parse_valor_br("R$ 8.000,00") == Decimal("8000.00")
    assert parse_valor_br("500") == Decimal("500")


def test_parse_valor_br_invalido():
    with pytest.raises(ValueError):
        parse_valor_br("abc")
    with pytest.raises(ValueError):
        parse_valor_br("")


def test_idade_em_anos():
    # Aniversario ainda nao chegou no ano de referencia.
    assert idade_em_anos(date(1990, 12, 31), date(2026, 8, 16)) == 35
    # Aniversario ja passou.
    assert idade_em_anos(date(1990, 1, 1), date(2026, 8, 16)) == 36
    # Exatamente no aniversario.
    assert idade_em_anos(date(2008, 8, 16), date(2026, 8, 16)) == 18

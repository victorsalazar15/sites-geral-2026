"""Validacao e formatacao de documentos, datas e valores."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation


def somente_digitos(valor: str) -> str:
    return re.sub(r"\D", "", valor or "")


def parse_data_br(valor: str) -> date | None:
    """Le uma data no formato dd/mm/aaaa (o que a mascara produz).

    Tambem aceita aaaa-mm-dd para nao quebrar formularios que usem input date.
    Devolve None quando o texto esta vazio; levanta ValueError se for invalido.
    """
    texto = (valor or "").strip()
    if not texto:
        return None

    if "-" in texto:
        return date.fromisoformat(texto)

    digitos = somente_digitos(texto)
    if len(digitos) != 8:
        raise ValueError("Data invalida. Use o formato dd/mm/aaaa.")

    dia, mes, ano = int(digitos[:2]), int(digitos[2:4]), int(digitos[4:])
    try:
        return date(ano, mes, dia)
    except ValueError as exc:
        raise ValueError("Data invalida. Confira dia, mes e ano.") from exc


def parse_valor_br(valor: str) -> Decimal:
    """Le um valor monetario aceitando 1.234,56 ou 1234.56."""
    texto = (valor or "").strip()
    if not texto:
        raise ValueError("Informe um valor.")

    texto = texto.replace("R$", "").strip()
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")

    try:
        return Decimal(texto)
    except InvalidOperation as exc:
        raise ValueError("Valor invalido.") from exc


def idade_em_anos(nascimento: date, referencia: date | None = None) -> int:
    hoje = referencia or date.today()
    anos = hoje.year - nascimento.year
    if (hoje.month, hoje.day) < (nascimento.month, nascimento.day):
        anos -= 1
    return anos


def telefone_valido(telefone: str) -> bool:
    """Fixo com DDD tem 10 digitos e celular tem 11."""
    return len(somente_digitos(telefone)) in (10, 11)


def formatar_telefone(telefone: str) -> str:
    d = somente_digitos(telefone)
    if len(d) == 11:
        return f"({d[:2]}) {d[2:7]}-{d[7:]}"
    if len(d) == 10:
        return f"({d[:2]}) {d[2:6]}-{d[6:]}"
    return telefone


def cpf_valido(cpf: str) -> bool:
    numeros = somente_digitos(cpf)
    if len(numeros) != 11 or numeros == numeros[0] * 11:
        return False

    for tamanho in (9, 10):
        soma = sum(int(numeros[i]) * (tamanho + 1 - i) for i in range(tamanho))
        digito = (soma * 10) % 11
        digito = 0 if digito == 10 else digito
        if digito != int(numeros[tamanho]):
            return False
    return True


def formatar_cpf(cpf: str) -> str:
    numeros = somente_digitos(cpf)
    if len(numeros) != 11:
        return cpf
    return f"{numeros[:3]}.{numeros[3:6]}.{numeros[6:9]}-{numeros[9:]}"

"""Validadores server-side. Nunca confiar apenas na mascara/validacao do
navegador -- o servidor e a autoridade final sobre todo dado recebido."""

import re

CPF_DIGITS_RE = re.compile(r"\D+")
SENHA_ESPECIAL_RE = re.compile(r"[^A-Za-z0-9]")


def only_digits(value):
    return CPF_DIGITS_RE.sub("", value or "")


def valida_cpf(cpf):
    """Valida o CPF pelo algoritmo real dos digitos verificadores (modulo 11),
    nao apenas o formato. Rejeita sequencias obviamente invalidas
    (000.000.000-00, 111.111.111-11, etc.)."""
    digits = only_digits(cpf)
    if len(digits) != 11:
        return False
    if digits == digits[0] * 11:
        return False

    def calc_digit(base):
        soma = sum(int(d) * peso for d, peso in zip(base, range(len(base) + 1, 1, -1)))
        resto = (soma * 10) % 11
        return 0 if resto == 10 else resto

    d1 = calc_digit(digits[:9])
    d2 = calc_digit(digits[:9] + str(d1))
    return digits[-2:] == f"{d1}{d2}"


def formata_cpf(cpf):
    digits = only_digits(cpf)
    if len(digits) != 11:
        return cpf
    return f"{digits[0:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:11]}"


def valida_celular(telefone):
    digits = only_digits(telefone)
    return len(digits) in (10, 11)


def formata_celular(telefone):
    digits = only_digits(telefone)
    if len(digits) == 11:
        return f"({digits[0:2]}) {digits[2:7]}-{digits[7:11]}"
    if len(digits) == 10:
        return f"({digits[0:2]}) {digits[2:6]}-{digits[6:10]}"
    return telefone


def valida_senha_forte(senha):
    """Mesmas regras ja mostradas ao usuario na UI original (Passo 1):
    6+ caracteres, maiuscula, minuscula, numero e caractere especial."""
    if not senha or len(senha) < 6:
        return False
    if not re.search(r"[A-Z]", senha):
        return False
    if not re.search(r"[a-z]", senha):
        return False
    if not re.search(r"[0-9]", senha):
        return False
    if not SENHA_ESPECIAL_RE.search(senha):
        return False
    return True


def valida_data_iso(value):
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or ""))

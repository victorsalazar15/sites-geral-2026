"""Normalizacao de texto livre antes de gravar no banco.

Isto e uma camada extra de higiene de dados -- a defesa real contra XSS e o
autoescape do Jinja2 (nunca desligado, nunca usamos `|safe` em dado de
usuario) e contra SQL injection e o uso exclusivo de queries parametrizadas
(ver db/connection.py). Aqui so removemos caracteres de controle, colapsamos
espacos e limitamos o tamanho, para nao guardar lixo binario/absurdo em
campos de texto."""

import re
import unicodedata

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_WHITESPACE_RE = re.compile(r"\s+")


def clean_text(value, max_length=255):
    if value is None:
        return ""
    value = unicodedata.normalize("NFC", str(value))
    value = _CONTROL_CHARS_RE.sub("", value)
    value = _WHITESPACE_RE.sub(" ", value).strip()
    return value[:max_length]


def clean_email(value):
    return clean_text(value, max_length=254).lower()

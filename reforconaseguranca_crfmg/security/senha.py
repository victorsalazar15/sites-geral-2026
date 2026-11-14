"""Wrapper de verificacao de senha. `check_password_hash` do Werkzeug so trata
o caso do hash vir sem os 3 pedacos "metodo$salt$hash" -- qualquer erro dentro
do proprio calculo (ex.: hash gravado com "scrypt", mas o Python/OpenSSL do
servidor rodando a checagem nao tem suporte a scrypt) sobe cru e vira 500. Aqui
tratamos como senha invalida em vez de estourar a request inteira."""

import logging

from werkzeug.security import check_password_hash

logger = logging.getLogger(__name__)


def verifica_senha(hash_armazenado, senha):
    if not hash_armazenado:
        return False
    try:
        return check_password_hash(hash_armazenado, senha)
    except ValueError:
        logger.exception("Falha ao verificar hash de senha (metodo nao suportado no ambiente).")
        return False

"""Cria ou atualiza um usuario de acesso ao sistema.

    python criar_usuario.py                          (pergunta os dados)
    python criar_usuario.py email@dominio.com senha "Nome do usuario"

Se o e-mail ja existir, a senha e o nome sao atualizados.
"""

import getpass
import sys

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Usuario
from app.security import gerar_hash


def salvar(email: str, senha: str, nome: str) -> None:
    email = email.strip().lower()
    if not email or not senha:
        print("E-mail e senha sao obrigatorios.")
        sys.exit(1)

    with SessionLocal() as db:
        usuario = db.scalar(select(Usuario).where(Usuario.email == email))
        if usuario is None:
            db.add(Usuario(nome=nome or email, email=email, senha_hash=gerar_hash(senha)))
            acao = "criado"
        else:
            usuario.senha_hash = gerar_hash(senha)
            usuario.ativo = True
            if nome:
                usuario.nome = nome
            acao = "atualizado"
        db.commit()

    print(f"Usuario {acao}: {email}")


def main() -> None:
    if len(sys.argv) >= 3:
        email = sys.argv[1]
        senha = sys.argv[2]
        nome = sys.argv[3] if len(sys.argv) > 3 else ""
    else:
        email = input("E-mail: ")
        senha = getpass.getpass("Senha: ")
        nome = input("Nome (opcional): ")

    salvar(email, senha, nome)


if __name__ == "__main__":
    main()

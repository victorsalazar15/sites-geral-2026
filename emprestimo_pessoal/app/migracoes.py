"""Ajustes de schema em tabelas que ja existem.

`Base.metadata.create_all` cria tabelas novas, mas nunca altera as antigas.
Como o projeto nao usa Alembic, as colunas adicionadas depois do primeiro
deploy entram por aqui. Cada passo checa o information_schema antes de rodar,
entao a funcao pode ser executada em todo start sem efeito colateral.
"""

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.config import settings

# (tabela, coluna, definicao SQL)
COLUNAS = [
    ("clientes", "data_nascimento", "DATE NULL AFTER email"),
    ("clientes", "senha_hash", "VARCHAR(255) NULL"),
    ("clientes", "acesso_ativo", "TINYINT(1) NOT NULL DEFAULT 1"),
    ("clientes", "ultimo_acesso", "DATETIME NULL"),
]

# (tabela, nome do indice, definicao SQL)
INDICES = [
    ("clientes", "uq_clientes_email", "UNIQUE INDEX uq_clientes_email (email)"),
]


def _coluna_existe(conn, tabela: str, coluna: str) -> bool:
    return bool(
        conn.execute(
            text(
                "SELECT 1 FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = :schema AND TABLE_NAME = :tabela "
                "AND COLUMN_NAME = :coluna"
            ),
            {"schema": settings.db_name, "tabela": tabela, "coluna": coluna},
        ).first()
    )


def _tabela_existe(conn, tabela: str) -> bool:
    return bool(
        conn.execute(
            text(
                "SELECT 1 FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = :schema AND TABLE_NAME = :tabela"
            ),
            {"schema": settings.db_name, "tabela": tabela},
        ).first()
    )


def _indice_existe(conn, tabela: str, indice: str) -> bool:
    return bool(
        conn.execute(
            text(
                "SELECT 1 FROM information_schema.STATISTICS "
                "WHERE TABLE_SCHEMA = :schema AND TABLE_NAME = :tabela "
                "AND INDEX_NAME = :indice"
            ),
            {"schema": settings.db_name, "tabela": tabela, "indice": indice},
        ).first()
    )


def aplicar(engine: Engine) -> None:
    aplicadas = []

    with engine.begin() as conn:
        for tabela, coluna, definicao in COLUNAS:
            if not _tabela_existe(conn, tabela):
                continue
            if _coluna_existe(conn, tabela, coluna):
                continue
            conn.execute(text(f"ALTER TABLE `{tabela}` ADD COLUMN `{coluna}` {definicao}"))
            aplicadas.append(f"{tabela}.{coluna}")

        for tabela, indice, definicao in INDICES:
            if not _tabela_existe(conn, tabela) or _indice_existe(conn, tabela, indice):
                continue
            try:
                conn.execute(text(f"ALTER TABLE `{tabela}` ADD {definicao}"))
                aplicadas.append(f"{tabela}.{indice}")
            except Exception as exc:  # indice unico barrado por dados duplicados
                print(f"Aviso: nao foi possivel criar {indice} em {tabela}: {exc}")

    if aplicadas:
        print("Migracoes aplicadas: " + ", ".join(aplicadas))

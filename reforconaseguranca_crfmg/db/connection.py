import sqlite3
from pathlib import Path

from flask import current_app, g

from .migrations import aplica_colunas_faltando, migra_situacao_regular

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE_PATH"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    """Cria o schema do zero se o banco nao existir, e adiciona colunas que
    schema.sql passou a exigir mas que um banco ja existente ainda nao tem
    (ver db/migrations.py). Roda sempre que o app inicia -- nunca precisa
    criar tabela/coluna manualmente."""
    Path(app.config["DATABASE_PATH"]).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(app.config["DATABASE_PATH"]) as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        aplica_colunas_faltando(conn)
        migra_situacao_regular(conn)
        conn.commit()


def query_one(sql, params=()):
    """SELECT que retorna uma linha (ou None). `sql` deve usar apenas
    placeholders "?" -- nunca formatar valores diretamente na string."""
    return get_db().execute(sql, params).fetchone()


def query_all(sql, params=()):
    return get_db().execute(sql, params).fetchall()


def execute(sql, params=()):
    """INSERT/UPDATE/DELETE parametrizado. Faz commit e devolve o cursor
    (use `.lastrowid` para pegar o id gerado por um INSERT)."""
    db = get_db()
    cursor = db.execute(sql, params)
    db.commit()
    return cursor


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db(app)

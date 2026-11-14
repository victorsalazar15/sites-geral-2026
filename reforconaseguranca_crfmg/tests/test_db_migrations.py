import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.connection import init_db
from db.migrations import COLUNAS_ESPERADAS


class _FakeApp:
    def __init__(self, database_path):
        self.config = {"DATABASE_PATH": database_path}


def test_banco_novo_e_criado_do_zero_automaticamente(tmp_path):
    db_path = tmp_path / "novo.sqlite3"
    assert not db_path.exists()

    init_db(_FakeApp(str(db_path)))

    assert db_path.exists()
    conn = sqlite3.connect(db_path)
    tabelas = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert set(COLUNAS_ESPERADAS) <= tabelas


def test_banco_antigo_ganha_colunas_e_tabelas_novas_sem_perder_dado(tmp_path):
    db_path = tmp_path / "antigo.sqlite3"
    conn = sqlite3.connect(db_path)
    conn.execute(
        """CREATE TABLE inscricoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            draft_uid TEXT NOT NULL UNIQUE,
            cpf TEXT NOT NULL,
            tipo_inscricao TEXT NOT NULL,
            passo_atual INTEGER NOT NULL DEFAULT 1,
            concluida INTEGER NOT NULL DEFAULT 0
        )"""
    )
    conn.execute(
        "INSERT INTO inscricoes (draft_uid, cpf, tipo_inscricao) VALUES ('abc123', '02062161654', 'farmaceutico')"
    )
    conn.commit()
    conn.close()

    init_db(_FakeApp(str(db_path)))

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    colunas = {row[1] for row in conn.execute("PRAGMA table_info(inscricoes)")}
    assert set(COLUNAS_ESPERADAS["inscricoes"]) <= colunas

    tabelas = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert set(COLUNAS_ESPERADAS) <= tabelas

    linha = conn.execute("SELECT * FROM inscricoes WHERE draft_uid = 'abc123'").fetchone()
    assert linha["cpf"] == "02062161654"


def test_rodar_init_db_duas_vezes_e_idempotente(tmp_path):
    db_path = tmp_path / "duas_vezes.sqlite3"
    app = _FakeApp(str(db_path))

    init_db(app)
    init_db(app)  # nao deve lancar erro de "duplicate column" nem duplicar dados

    conn = sqlite3.connect(db_path)
    total = conn.execute("SELECT COUNT(*) FROM inscricoes").fetchone()[0]
    assert total == 0

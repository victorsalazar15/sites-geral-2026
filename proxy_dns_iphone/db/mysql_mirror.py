"""Gera periodicamente um espelho em SQLite do banco MySQL do backend Django,
so com as tabelas que o motor de decisao do iPhone precisa (ChildDevice /
SiteRule / GlobalSiteRule).

Existe pra VPS3 continuar recebendo esses dados exatamente como ja recebia
antes da migracao SQLite -> MySQL (via sync-django-db.service, que puxa um
arquivo por SSH restrito) -- sem precisar dar acesso de rede ao MySQL de
verdade pra outra VPS. So roda na VPS1, onde o MySQL esta local.

Uso: python -m db.mysql_mirror
"""
import asyncio
import logging
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import aiomysql

import config

logger = logging.getLogger("db.mysql_mirror")

MIRROR_INTERVAL = float(os.environ.get("PDNS_MIRROR_INTERVAL", "5.0"))
MIRROR_PATH = os.environ.get("PDNS_MIRROR_PATH", str(config.BASE_DIR / "data" / "mysql_mirror.sqlite3"))

_SCHEMA = """
CREATE TABLE core_childdevice (
    id INTEGER PRIMARY KEY,
    device_identifier VARCHAR(200) NOT NULL,
    name VARCHAR(100) NOT NULL
);
CREATE TABLE core_siterule (
    id INTEGER PRIMARY KEY,
    device_id INTEGER NOT NULL,
    domain VARCHAR(253) NOT NULL,
    path VARCHAR(500) NOT NULL DEFAULT '',
    rule_type VARCHAR(10) NOT NULL,
    redirect_to VARCHAR(253) NOT NULL DEFAULT '',
    redirect_to_path VARCHAR(500) NOT NULL DEFAULT '',
    is_active BOOL NOT NULL DEFAULT 1,
    capture_body BOOL NOT NULL DEFAULT 0,
    replace_response_find TEXT NOT NULL DEFAULT '',
    replace_response_with TEXT NOT NULL DEFAULT '',
    mock_response_enabled BOOL NOT NULL DEFAULT 0,
    mock_response_status INTEGER NOT NULL DEFAULT 200,
    mock_response_headers TEXT NOT NULL DEFAULT '',
    mock_response_body TEXT NOT NULL DEFAULT ''
);
CREATE TABLE core_globalsiterule (
    id INTEGER PRIMARY KEY,
    domain VARCHAR(253) NOT NULL,
    path VARCHAR(500) NOT NULL DEFAULT '',
    rule_type VARCHAR(10) NOT NULL,
    redirect_to VARCHAR(253) NOT NULL DEFAULT '',
    redirect_to_path VARCHAR(500) NOT NULL DEFAULT '',
    is_active BOOL NOT NULL DEFAULT 1,
    capture_body BOOL NOT NULL DEFAULT 0,
    replace_response_find TEXT NOT NULL DEFAULT '',
    replace_response_with TEXT NOT NULL DEFAULT '',
    mock_response_enabled BOOL NOT NULL DEFAULT 0,
    mock_response_status INTEGER NOT NULL DEFAULT 200,
    mock_response_headers TEXT NOT NULL DEFAULT '',
    mock_response_body TEXT NOT NULL DEFAULT ''
);
"""


async def _fetch_all():
    conn = await aiomysql.connect(
        host=config.DJANGO_MYSQL_HOST,
        port=config.DJANGO_MYSQL_PORT,
        user=config.DJANGO_MYSQL_USER,
        password=config.DJANGO_MYSQL_PASSWORD,
        db=config.DJANGO_MYSQL_DATABASE,
        cursorclass=aiomysql.cursors.DictCursor,
        autocommit=True,
    )
    try:
        async with conn.cursor() as cur:
            await cur.execute("SELECT id, device_identifier, name FROM core_childdevice")
            devices = await cur.fetchall()
            await cur.execute(
                "SELECT id, device_id, domain, path, rule_type, redirect_to, redirect_to_path, "
                "is_active, capture_body, replace_response_find, replace_response_with, "
                "mock_response_enabled, mock_response_status, mock_response_headers, mock_response_body "
                "FROM core_siterule"
            )
            rules = await cur.fetchall()
            await cur.execute(
                "SELECT id, domain, path, rule_type, redirect_to, redirect_to_path, "
                "is_active, capture_body, replace_response_find, replace_response_with, "
                "mock_response_enabled, mock_response_status, mock_response_headers, mock_response_body "
                "FROM core_globalsiterule"
            )
            global_rules = await cur.fetchall()
    finally:
        conn.close()
    return devices, rules, global_rules


def _write_mirror(devices, rules, global_rules, path):
    # Escreve num arquivo temporario e so troca pelo nome final no fim (rename
    # atomico) -- assim a VPS3 nunca pega o arquivo pela metade no meio de uma
    # atualizacao (o mesmo tipo de corrupcao transitoria que ja vimos antes).
    tmp_path = f"{path}.tmp"
    Path(tmp_path).unlink(missing_ok=True)
    conn = sqlite3.connect(tmp_path)
    try:
        conn.executescript(_SCHEMA)
        conn.executemany(
            "INSERT INTO core_childdevice (id, device_identifier, name) VALUES (?, ?, ?)",
            [(d["id"], d["device_identifier"], d["name"]) for d in devices],
        )
        conn.executemany(
            "INSERT INTO core_siterule "
            "(id, device_id, domain, path, rule_type, redirect_to, redirect_to_path, is_active, capture_body, "
            "replace_response_find, replace_response_with, mock_response_enabled, mock_response_status, "
            "mock_response_headers, mock_response_body) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (r["id"], r["device_id"], r["domain"], r["path"], r["rule_type"],
                 r["redirect_to"], r["redirect_to_path"], r["is_active"], r["capture_body"],
                 r["replace_response_find"], r["replace_response_with"], r["mock_response_enabled"],
                 r["mock_response_status"], r["mock_response_headers"], r["mock_response_body"])
                for r in rules
            ],
        )
        conn.executemany(
            "INSERT INTO core_globalsiterule "
            "(id, domain, path, rule_type, redirect_to, redirect_to_path, is_active, capture_body, "
            "replace_response_find, replace_response_with, mock_response_enabled, mock_response_status, "
            "mock_response_headers, mock_response_body) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (g["id"], g["domain"], g["path"], g["rule_type"],
                 g["redirect_to"], g["redirect_to_path"], g["is_active"], g["capture_body"],
                 g["replace_response_find"], g["replace_response_with"], g["mock_response_enabled"],
                 g["mock_response_status"], g["mock_response_headers"], g["mock_response_body"])
                for g in global_rules
            ],
        )
        conn.commit()
    finally:
        conn.close()
    os.replace(tmp_path, path)


async def _loop():
    Path(MIRROR_PATH).parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            devices, rules, global_rules = await _fetch_all()
            _write_mirror(devices, rules, global_rules, MIRROR_PATH)
            logger.info(
                "espelho atualizado: %d aparelhos, %d regras, %d regras globais",
                len(devices), len(rules), len(global_rules),
            )
        except Exception:
            logger.exception("falha ao atualizar espelho MySQL -> SQLite")
        await asyncio.sleep(MIRROR_INTERVAL)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(_loop())

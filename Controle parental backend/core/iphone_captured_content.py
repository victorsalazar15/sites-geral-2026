"""Leitura (somente leitura) do conteudo completo (request/response)
capturado pelo proxy quando uma regra tem capture_body ligado.

Diferente do iphone_query_log.py (que le direto de um arquivo na mesma VPS
do Django): essa captura acontece de verdade numa VPS SEPARADA, onde roda o
proxy.tls_proxy/proxy.http_redirect (ver PDNS_PROXY_IP no perfil
.mobileconfig -- e uma VPS diferente da que hospeda este painel). Nao existe
acesso direto daqui pra la; um servico nesta VPS (scripts/sync_captured_content.sh,
systemd sync-captured-content.service) puxa por SSH uma copia do arquivo de
captura da outra VPS pra um caminho local, e e esse caminho local que a
gente le aqui -- mesmo principio do sync_django_db.sh que ja existe pras
regras, so que na direcao contraria.
"""
import os
import sqlite3
from pathlib import Path

CAPTURED_CONTENT_DB_PATH = os.environ.get(
    "PARENTAL_CAPTURED_CONTENT_DB_PATH",
    str(Path(r"C:\Users\Micro\Documents\Scorpion\proxy_dns_iphone\data\synced_captured_content.db")),
)


def captured_content_available() -> bool:
    return Path(CAPTURED_CONTENT_DB_PATH).exists()


def _connect():
    uri = f"file:{Path(CAPTURED_CONTENT_DB_PATH).as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def fetch_captured_content_list(token: str, domain_like: str = None, limit: int = 300) -> list[dict]:
    if not captured_content_available():
        return []
    sql = (
        "SELECT id, ts, domain, path, method, response_status, status, error_detail "
        "FROM captured_content WHERE device_token = ?"
    )
    params = [token]
    if domain_like:
        sql += " AND domain LIKE ?"
        params.append(f"%{domain_like}%")
    sql += " ORDER BY ts DESC LIMIT ?"
    params.append(limit)
    try:
        conn = _connect()
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return []
    return [dict(r) for r in rows]


def fetch_captured_content_detail(token: str, entry_id: int) -> dict | None:
    """Escopado pelo token do aparelho -- um pai nao consegue ver a captura
    de outro aparelho so adivinhando o id na URL."""
    if not captured_content_available():
        return None
    try:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT * FROM captured_content WHERE id = ? AND device_token = ?",
                (entry_id, token),
            ).fetchone()
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return None
    return dict(row) if row else None


def fetch_all_captured_content(domain_like: str = None, limit: int = 500) -> list[dict]:
    """Igual a fetch_captured_content_list, so que sem escopar por aparelho
    -- todas as capturas de todos os aparelhos juntas, mais recentes
    primeiro. Usado pela tela geral (fora de um dispositivo especifico)."""
    if not captured_content_available():
        return []
    sql = "SELECT id, ts, domain, path, method, response_status, status, error_detail, device_token FROM captured_content WHERE 1=1"
    params = []
    if domain_like:
        sql += " AND domain LIKE ?"
        params.append(f"%{domain_like}%")
    sql += " ORDER BY ts DESC LIMIT ?"
    params.append(limit)
    try:
        conn = _connect()
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return []
    return [dict(r) for r in rows]


def fetch_captured_content_by_id(entry_id: int) -> dict | None:
    """Igual a fetch_captured_content_detail, so que sem escopar por
    aparelho -- usado pela tela geral, onde a lista ja mistura todo mundo."""
    if not captured_content_available():
        return None
    try:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM captured_content WHERE id = ?", (entry_id,)).fetchone()
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return None
    return dict(row) if row else None


def latest_capture_entry_any_device(domain: str) -> dict | None:
    """Igual a latest_capture_entry, so que sem escopar por aparelho -- usado
    na tela geral (todos os aparelhos), onde uma regra geral pode estar
    sendo usada por qualquer um deles."""
    if not captured_content_available():
        return None
    try:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT id, status FROM captured_content WHERE domain = ? ORDER BY ts DESC LIMIT 1",
                (domain,),
            ).fetchone()
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return None
    return dict(row) if row else None


def latest_capture_entry(token: str, domain: str) -> dict | None:
    """Id + status da captura mais recente pra esse dominio+aparelho -- usado
    pra mostrar o alerta (ex: "provavel pinning") e linkar direto pro painel
    de detalhe sem precisar passar pela lista geral."""
    if not captured_content_available():
        return None
    try:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT id, status FROM captured_content WHERE device_token = ? AND domain = ? "
                "ORDER BY ts DESC LIMIT 1",
                (token, domain),
            ).fetchone()
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return None
    return dict(row) if row else None


def latest_capture_status(token: str, domain: str) -> str | None:
    """Status da captura mais recente pra esse dominio+aparelho -- usado pra
    mostrar o alerta (ex: "provavel pinning") do lado da regra no painel."""
    if not captured_content_available():
        return None
    try:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT status FROM captured_content WHERE device_token = ? AND domain = ? "
                "ORDER BY ts DESC LIMIT 1",
                (token, domain),
            ).fetchone()
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return None
    return row["status"] if row else None

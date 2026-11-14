# painel_routes.py
import datetime as dt
import uuid
from typing import Callable, Any, Optional, Dict, List

import pymysql
from flask import Blueprint, request, jsonify

# ============================================================
# BOOTSTRAP
# ============================================================

painel_bp = Blueprint("painel", __name__)
_db_conn_factory: Optional[Callable[[], Any]] = None


def init_painel(db_conn_callable: Callable[[], Any]):
    """O app principal injeta a função que abre conexões."""
    global _db_conn_factory
    _db_conn_factory = db_conn_callable


def _conn():
    if not _db_conn_factory:
        raise RuntimeError("db_conn não foi inicializado.")
    return _db_conn_factory()


# ============================================================
# UTIL
# ============================================================

def _uuid() -> str:
    return str(uuid.uuid4())


# ============================================================
# RASTREIO (a única tabela auxiliar que faz sentido existir)
# ============================================================

def ensure_painel_tables(db_conn_callable: Callable[[], Any]):
    """
    Cria SOMENTE a tabela de rastreio (pois processos não existem mais).
    """
    conn = db_conn_callable()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            # Tabela simples
            cur.execute("""
                CREATE TABLE IF NOT EXISTS rastreios (
                  id CHAR(36) PRIMARY KEY,
                  dados_id CHAR(36) NOT NULL,
                  codigo VARCHAR(64) NOT NULL,
                  criado_em DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
                  expires_at DATETIME(6) NOT NULL,
                  INDEX idx_rast_dados (dados_id),
                  INDEX idx_rast_exp (expires_at),
                  CONSTRAINT fk_rast_lead FOREIGN KEY (dados_id)
                    REFERENCES dados_global(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)

            # EVENT de limpeza
            cur.execute("DROP EVENT IF EXISTS ev_rast_purge;")
            cur.execute("""
                CREATE EVENT ev_rast_purge
                ON SCHEDULE EVERY 1 DAY
                DO
                  DELETE FROM rastreios WHERE expires_at <= NOW();
            """)
        conn.commit()
    finally:
        conn.close()


def _purge_expired_rastreios(conn):
    """Fallback manual caso EVENT esteja desabilitado."""
    with conn.cursor(pymysql.cursors.DictCursor) as cur:
        cur.execute("DELETE FROM rastreios WHERE expires_at <= NOW();")


# ============================================================
# LEADS
# ============================================================

def _fetch_leads(cur, email: str) -> List[Dict]:
    """
    Lê a tabela dados_global REALMENTE como ela é hoje.
    """
    cur.execute("""
        SELECT
            id, pais, country_name,
            email, telefone_e164,
            nome_completo, nome_curso,
            processo_fases,
            criado_em, atualizado_em
        FROM dados_global
        WHERE LOWER(email)=LOWER(%s)
        ORDER BY criado_em DESC
    """, (email,))
    return cur.fetchall() or []


def _fetch_rastreio(cur, dados_id: str) -> Optional[Dict]:
    """
    Busca o rastreio mais recente e não expirado de um lead.
    """
    cur.execute("""
        SELECT id, dados_id, codigo, criado_em, expires_at
        FROM rastreios
        WHERE dados_id=%s AND expires_at > NOW()
        ORDER BY criado_em DESC
        LIMIT 1
    """, (dados_id,))
    return cur.fetchone()


# ============================================================
# ENDPOINTS
# ============================================================

@painel_bp.get("/login")
def painel_login_get():
    """
    GET /painel/login?email=...
    Retorna APENAS leads + rastreio.
    """
    email = (request.args.get("email") or "").strip().lower()
    if not email:
        return jsonify(ok=False, error="email é obrigatório"), 400

    conn = _conn()
    try:
        _purge_expired_rastreios(conn)

        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            leads = _fetch_leads(cur, email)

            # anexa rastreio ao lead
            for l in leads:
                rast = _fetch_rastreio(cur, l["id"])
                l["rastreio_codigo"] = rast["codigo"] if rast else None
                l["rastreio_expires_at"] = rast["expires_at"] if rast else None

        return jsonify(
            ok=True,
            leads=leads,
            correios_base="https://rastreamento.correios.com.br/app/index.php#/rastreamento"
        )

    finally:
        conn.close()


@painel_bp.post("/login")
def painel_login_post():
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower()
    if not email:
        return jsonify(ok=False, error="email é obrigatório"), 400

    conn = _conn()
    try:
        _purge_expired_rastreios(conn)

        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            leads = _fetch_leads(cur, email)

            for l in leads:
                rast = _fetch_rastreio(cur, l["id"])
                l["rastreio_codigo"] = rast["codigo"] if rast else None
                l["rastreio_expires_at"] = rast["expires_at"] if rast else None

        return jsonify(
            ok=True,
            leads=leads,
            correios_base="https://rastreamento.correios.com.br/app/index.php#/rastreamento"
        )

    finally:
        conn.close()


# ============================================================
# RASTREIO
# ============================================================

@painel_bp.post("/rastreio/set")
def painel_set_rastreio():
    """
    Define código de rastreio para um aluno.
    body: { dados_id, codigo }
    """
    payload = request.get_json(silent=True) or {}

    dados_id = (payload.get("dados_id") or "").strip()
    codigo = (payload.get("codigo") or "").strip()

    if not dados_id or not codigo:
        return jsonify(ok=False, error="dados_id e codigo são obrigatórios"), 400

    now = dt.datetime.utcnow()
    expires_at = now + dt.timedelta(days=10)

    conn = _conn()
    try:
        _purge_expired_rastreios(conn)

        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute("SELECT id FROM dados_global WHERE id=%s", (dados_id,))
            if not cur.fetchone():
                return jsonify(ok=False, error="lead não encontrado"), 404

            rid = _uuid()
            cur.execute("""
                INSERT INTO rastreios (id, dados_id, codigo, criado_em, expires_at)
                VALUES (%s,%s,%s,%s,%s)
            """, (rid, dados_id, codigo, now, expires_at))

        conn.commit()

        return jsonify(
            ok=True,
            rastreio_id=rid,
            expires_at=expires_at.isoformat()
        )

    finally:
        conn.close()


@painel_bp.get("/rastreio/<dados_id>")
def painel_get_rastreio(dados_id: str):
    """
    Retorna o rastreio não expirado mais recente.
    """
    conn = _conn()
    try:
        _purge_expired_rastreios(conn)

        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            row = _fetch_rastreio(cur, dados_id)

        return jsonify(
            ok=True,
            rastreio=row,
            correios_base="https://rastreamento.correios.com.br/app/index.php#/rastreamento"
        )

    finally:
        conn.close()

# routes/ref_owner.py
# =============================================================================
#  MIDDLEWARE DE DONO/REFERÊNCIA — V2 (REESCRITO DO ZERO)
#
#  Objetivos:
#   - Não usar coluna 'slug' no banco e não depender de tabela employees.
#   - Suportar DOIS tipos de link:
#       (A) PÚBLICO (para cliente): URL curta e bonita com APENAS ?aid=ID&by=NOME
#           * Ex.: https://site.com/?aid=12&by=victor-salazar
#           * Não exige dd_token.
#           * Atribui o "dono" (owner) via URL e pode persistir em cookie.
#       (B) PRIVADO (para admin/painel): URL assinada com aid/by/exp/sig
#           * Exige dd_token + inatividade + assinatura (segurança total).
#   - Preencher g.adm_owner_* para INSERT/UPDATE (owner_kwargs()).
#   - Renovar cookie de sessão do admin (dd_token) nas rotas privadas.
#   - Fornecer endpoints utilitários para gerar link:
#       • /__ref/share  (gera URL PÚBLICA curta — botão "Copiar URL")
#       • /__ref/admin  (gera URL PRIVADA assinada para o painel)
#
#  Como usar no app.py:
#      from routes.ref_owner import (
#          ref_owner_bp, init_ref_owner, ensure_adm_owner_columns,
#          owner_kwargs
#      )
#      init_ref_owner(db_conn_callable=db_conn, public_prefixes=[... opcional ...])
#      app.register_blueprint(ref_owner_bp)
#      with db_conn() as c: ensure_adm_owner_columns(c)
#
#  Observações:
#   - Para o fluxo público (cliente), o link pode permanecer NA URL o tempo todo
#     (tu prefere “não inativo”), OU você pode optar por salvar em cookie.
#   - Para endpoints que recebem dados do cliente (ex.: /save_draft, /step, ...),
#     deixe essas rotas como PÚBLICAS na lista de prefixes, e este middleware
#     resolve o owner a partir da URL/cookie para que owner_kwargs() funcione.
# =============================================================================

import os
import re
import hmac
import time
import hashlib
from typing import Optional, Tuple, Dict, Any, Iterable

from flask import Blueprint, request, redirect, g, make_response, jsonify

# =============================================================================
# Configurações
# =============================================================================

# Segredo HMAC (só para link PRIVADO). Troque em produção!
REF_SECRET: str = os.getenv("DD_REF_SECRET", "mude-isto-para-um-segredo-forte")

# TTL padrão para link PRIVADO (em dias)
REF_LINK_TTL_DAYS: int = int(os.getenv("REF_LINK_TTL_DAYS", "7"))

# URL de login (se None, responde 401 JSON quando faltar auth)
REF_LOGIN_URL: Optional[str] = os.getenv("REF_LOGIN_URL")

# Janela de inatividade (minutos) para o sliding window da sessão do admin
INATIVIDADE_MIN: int = int(os.getenv("DD_INATIVIDADE_MIN", "30"))

# Cookie público (grava o ref do cliente, opcional)
PUBLIC_REF_COOKIE: str = os.getenv("PUBLIC_REF_COOKIE", "ref_owner_pub")

# Se True, quando receber ?aid/&?by em página pública, grava cookie PUBLIC_REF_COOKIE
PUBLIC_SAVE_COOKIE: bool = (os.getenv("PUBLIC_SAVE_COOKIE", "1") == "1")

# Prefixos públicos padrão (não exigem dd_token nem assinatura)
# em routes/ref_owner.py (se quiser alterar o default)
DEFAULT_PUBLIC_PREFIXES = (
    "/static", "/favicon.ico", "/health",
    "/registration",
    "/detect_ip",
    "/resume/", "/draft/",
    "/save_draft", "/step/", "/upload", "/submit", "/submit_address",
    "/painel/ui",
    "/login", "/logout",
    "/__ref/share",
    "/__ref/admin",
    "/admin"      # <<<<<< AQUI, O SEGREDO
)

# =============================================================================
# Blueprint e Wiring
# =============================================================================

ref_owner_bp = Blueprint("ref_owner", __name__)

_db_conn_callable = None  # será injetado pelo app


def _db():
    assert _db_conn_callable, "init_ref_owner() não foi chamado com db_conn_callable"
    return _db_conn_callable()


def init_ref_owner(db_conn_callable, public_prefixes: Optional[Iterable[str]] = None):
    """
    Chame no app.py antes de registrar o blueprint:

        init_ref_owner(db_conn_callable=db_conn, public_prefixes=[...])
        app.register_blueprint(ref_owner_bp)

    Você pode sobrescrever os prefixos públicos conforme teu fluxo.
    """
    global _db_conn_callable
    _db_conn_callable = db_conn_callable
    ref_owner_bp.public_prefixes = tuple(public_prefixes or DEFAULT_PUBLIC_PREFIXES)

# =============================================================================
# Utils base
# =============================================================================

def _mk_base_url() -> str:
    """
    Base URL respeitando reverse proxy (X-Forwarded-*).
    """
    scheme = (request.headers.get("X-Forwarded-Proto") or request.scheme or "http").split(",")[0].strip()
    host = request.headers.get("X-Forwarded-Host") or request.host
    return f"{scheme}://{host}"


def _slugify_nome(nome: Optional[str]) -> str:
    """
    Slug só em memória. Não salva em lugar nenhum.
    """
    import unicodedata
    s = unicodedata.normalize("NFKD", (nome or "").strip()).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s or "adm"


def _json(status: int, **payload):
    resp = make_response(jsonify(**payload), status)
    resp.headers["Content-Type"] = "application/json; charset=utf-8"
    return resp


# -----------------------------------------------------------------------------
# Tokens e HMAC (para link PRIVADO do admin)
# -----------------------------------------------------------------------------

def _get_bearer() -> Optional[str]:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth.split(None, 1)[1].strip()
    return None


def _get_url_token() -> Optional[str]:
    return request.args.get("dd_token") or request.form.get("dd_token") or request.headers.get("X-Token")


def _hmac_sig(aid: int, by: str, exp: int) -> str:
    payload = f"{aid}|{by}|{exp}".encode()
    return hmac.new(REF_SECRET.encode(), payload, hashlib.sha256).hexdigest()


def _validar_token_db(token: str) -> Optional[Dict[str, Any]]:
    """
    Verifica dd_token na tabela permanecer_logado.
    Retorna dict com user_id, role, etc. se válido.
    """
    if not token:
        return None
    conn = _db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, role, token, expires_at,
                       COALESCE(revoked,0) AS revoked,
                       flask_first_seen, flask_last_seen
                  FROM permanecer_logado
                 WHERE token=%s
                 LIMIT 1
                """,
                (token,),
            )
            r = cur.fetchone()
            if not r or int(r["revoked"]) == 1:
                return None
            return r
    finally:
        conn.close()


def _flask_guard_inatividade(token: str) -> bool:
    """
    Sliding window por inatividade local.
    """
    if not token:
        return False
    conn = _db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT flask_last_seen FROM permanecer_logado WHERE token=%s LIMIT 1", (token,))
            r = cur.fetchone()
            if not r:
                return False
            if r["flask_last_seen"] is not None:
                cur.execute("SELECT TIMESTAMPDIFF(MINUTE, %s, NOW()) AS dif", (r["flask_last_seen"],))
                dif = (cur.fetchone() or {}).get("dif") or 0
                if int(dif) >= INATIVIDADE_MIN:
                    return False
            cur.execute(
                """
                UPDATE permanecer_logado
                   SET flask_first_seen = COALESCE(flask_first_seen, NOW()),
                       flask_last_seen  = NOW()
                 WHERE token=%s
                """,
                (token,),
            )
            conn.commit()
            return True
    finally:
        conn.close()


def _redirect_login_and_clear_cookie():
    """
    Falha de auth nas PRIVADAS → manda pro login (se definido) e zera cookie.
    """
    if REF_LOGIN_URL:
        resp = redirect(REF_LOGIN_URL)
    else:
        resp = _json(401, ok=False, error="auth_required")
    resp.delete_cookie("dd_token", path="/")
    return resp


# -----------------------------------------------------------------------------
# Carregar ADM do banco (sem slug / sem employees)
# -----------------------------------------------------------------------------

def _carregar_adm(user_id: int) -> Optional[Dict[str, Any]]:
    """
    Retorna {id, nome, role} ou None.
    role efetivo: prioriza adms.role, senão usa is_super_admin.
    """
    conn = _db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nome, role, is_super_admin
                  FROM adms
                 WHERE id=%s
                 LIMIT 1
                """,
                (user_id,),
            )
            r = cur.fetchone()
            if not r:
                return None
            db_role = (r.get("role") or "").strip()
            is_super = int(r.get("is_super_admin") or 0) == 1
            role_eff = db_role if db_role in ("super_admin", "admin") else ("super_admin" if is_super else "admin")
            return {"id": int(r["id"]), "nome": (r.get("nome") or "").strip(), "role": role_eff}
    finally:
        conn.close()


# =============================================================================
# DDL utilitário (garante colunas de owner em dados_global)
# =============================================================================

def ensure_adm_owner_columns(conn):
    """
    Garante que dados_global tenha:
      - adm_owner_id   INT NULL
      - adm_owner_nome VARCHAR(191) NULL
      - adm_owner_slug VARCHAR(191) NULL
    e o índice idx_dg_owner(adm_owner_id).
    """
    with conn.cursor() as cur:
        for col, ddl in [
            ("adm_owner_id",   "ALTER TABLE dados_global ADD COLUMN adm_owner_id INT NULL"),
            ("adm_owner_nome", "ALTER TABLE dados_global ADD COLUMN adm_owner_nome VARCHAR(191) NULL"),
            ("adm_owner_slug", "ALTER TABLE dados_global ADD COLUMN adm_owner_slug VARCHAR(191) NULL"),
        ]:
            cur.execute(
                """
                SELECT COUNT(*) AS n
                  FROM information_schema.COLUMNS
                 WHERE TABLE_SCHEMA=DATABASE()
                   AND TABLE_NAME='dados_global'
                   AND COLUMN_NAME=%s
                """,
                (col,),
            )
            if not (cur.fetchone() or {}).get("n"):
                cur.execute(ddl)

        cur.execute(
            """
            SELECT COUNT(1) AS n
              FROM information_schema.statistics
             WHERE TABLE_SCHEMA=DATABASE()
               AND TABLE_NAME='dados_global'
               AND INDEX_NAME='idx_dg_owner'
            """
        )
        if not (cur.fetchone() or {}).get("n"):
            cur.execute("CREATE INDEX idx_dg_owner ON dados_global(adm_owner_id)")
    conn.commit()


# =============================================================================
# REF PÚBLICO (cliente): somente ?aid=ID&by=NOME
# =============================================================================

def build_public_share_query(aid: int, nome: str) -> Dict[str, str]:
    """
    Monta params para link PÚBLICO e curto: {'aid': '12', 'by': 'victor-salazar'}
    """
    return {"aid": str(int(aid)), "by": _slugify_nome(nome)}


def _resolve_public_owner_from_url_or_cookie() -> None:
    """
    Em rotas PÚBLICAS:
      - Lê ?aid e ?by, e preenche g.adm_owner_*.
      - Opcionalmente grava cookie PUBLIC_REF_COOKIE com "aid:by".
      - Se não houver na URL, tenta cookie PUBLIC_REF_COOKIE.
    """
    aid_s = request.args.get("aid")
    by = request.args.get("by")

    # Caso falte na URL, tenta cookie
    if not (aid_s and by):
        raw_cookie = request.cookies.get(PUBLIC_REF_COOKIE)
        if raw_cookie and ":" in raw_cookie:
            aid_s_c, by_c = raw_cookie.split(":", 1)
            aid_s = aid_s or aid_s_c
            by = by or by_c

    # Se conseguiu capturar aid e by, injeta no g
    try:
        if aid_s and by:
            aid = int(str(aid_s).strip())
            g.adm_owner_id = aid
            g.adm_owner_slug = _slugify_nome(by)
            # Nome “bonito” a partir do slug (opcional). Pode resolver do banco também:
            # adm = _carregar_adm(aid); if adm: g.adm_owner_nome = adm["nome"] else ...
            g.adm_owner_nome = by.replace("-", " ").title()
            # Cookie público (opcional)
            if PUBLIC_SAVE_COOKIE:
                g._set_public_ref_cookie = f"{aid}:{g.adm_owner_slug}"
    except Exception:
        # ignora falhas silenciosamente em público
        return


# =============================================================================
# REF PRIVADO (admin/painel): aid/by/exp/sig + dd_token
# =============================================================================

def _validate_private_ref() -> Tuple[bool, str]:
    """
    Confere aid/by/exp/sig na querystring (link privado).
    """
    aid = request.args.get("aid")
    by = request.args.get("by")
    exp = request.args.get("exp")
    sig = request.args.get("sig")

    if not (aid and by and exp and sig):
        return False, "missing_ref_params"

    try:
        aid_i = int(aid)
        exp_i = int(exp)
    except Exception:
        return False, "invalid_ref_params"

    if exp_i < int(time.time()):
        return False, "expired_ref_link"

    expected = _hmac_sig(aid_i, by, exp_i)
    if not hmac.compare_digest(expected, sig):
        return False, "bad_signature"

    return True, "ok"


def build_ref_query(aid: int, by_name_or_slug: str, ttl_days: Optional[int] = None) -> Dict[str, str]:
    """
    Gera dict com aid/by/exp/sig (PRIVADO).
    """
    by = _slugify_nome(by_name_or_slug)
    exp = int(time.time()) + (ttl_days or REF_LINK_TTL_DAYS) * 24 * 3600
    sig = _hmac_sig(int(aid), by, exp)
    return {"aid": str(int(aid)), "by": by, "exp": str(exp), "sig": sig}


def attach_or_replace_qs(url: str, params: Dict[str, str]) -> str:
    """
    Anexa/substitui parâmetros de querystring em 'url'.
    """
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
    parts = urlsplit(url)
    qs = dict(parse_qsl(parts.query, keep_blank_values=True))
    qs.update(params or {})
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(qs), parts.fragment))


# =============================================================================
# Middleware
# =============================================================================

@ref_owner_bp.before_app_request
def _ref_middleware():
    """
    Regras:
      • PÚBLICO (prefix presente em ref_owner_bp.public_prefixes):
          - NÃO exige dd_token.
          - Resolve owner de ?aid&?by OU de cookie público.
          - (Opcional) grava cookie público quando veio por URL.
      • PRIVADO (fora dos prefixos públicos):
          - Exige dd_token válido e inatividade OK.
          - Exige link PRIVADO aid/by/exp/sig válido.
          - user_id do token DEVE == aid do link.
          - Carrega ADM real do banco e injeta g.*.
          - Se dd_token chegou pela URL (primeiro hit), muda para cookie.
    """
    path = (request.path or "/")
    public_prefixes = getattr(ref_owner_bp, "public_prefixes", DEFAULT_PUBLIC_PREFIXES)

    # Fluxo PÚBLICO
    if any(path.startswith(p) for p in public_prefixes):
        _resolve_public_owner_from_url_or_cookie()
        return  # segue livre

    # Fluxo PRIVADO
    # 1) Token
    cookie_token = request.cookies.get("dd_token")
    token = cookie_token or _get_bearer() or _get_url_token()
    info = _validar_token_db(token)
    if not info:
        return _redirect_login_and_clear_cookie()

    # 2) Inatividade
    if not _flask_guard_inatividade(token):
        return _redirect_login_and_clear_cookie()

    # 3) Link PRIVADO (aid/by/exp/sig)
    ok, _ = _validate_private_ref()
    if not ok:
        return _redirect_login_and_clear_cookie()

    # 4) Cross-check: token.user_id == aid
    try:
        aid = int(request.args.get("aid", "").strip())
    except Exception:
        return _redirect_login_and_clear_cookie()

    if int(info["user_id"]) != aid:
        return _redirect_login_and_clear_cookie()

    # 5) Carregar ADM do banco e preencher g.*
    adm = _carregar_adm(aid)
    if not adm:
        return _redirect_login_and_clear_cookie()

    nome = adm.get("nome") or ""
    by_param = (request.args.get("by") or "").strip()
    owner_slug = by_param or _slugify_nome(nome) or f"adm{aid}"

    g.adm_owner_id = aid
    g.adm_owner_nome = nome
    g.adm_owner_slug = owner_slug
    g.adm_owner_role = adm.get("role")  # "super_admin" ou "admin"

    # 6) Se dd_token veio pela URL, migra para cookie e limpa da URL
    url_token = request.args.get("dd_token")
    if url_token and (not cookie_token or cookie_token != url_token):
        from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
        parts = urlsplit(request.url)
        qs = [(k, v) for (k, v) in parse_qsl(parts.query, keep_blank_values=True) if k != "dd_token"]
        destino = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(qs), parts.fragment))
        resp = redirect(destino)
        secure_flag = (request.is_secure or (request.headers.get("X-Forwarded-Proto", "").split(",")[0].lower() == "https"))
        resp.set_cookie("dd_token", url_token, max_age=INATIVIDADE_MIN * 60, path="/",
                        secure=secure_flag, httponly=True, samesite="Lax")
        return resp

    # 7) Marca para renovar cookie na saída
    g._refresh_cookie_token = token


@ref_owner_bp.after_app_request
def _after_ref(resp):
    """
    - Renova dd_token (PRIVADO).
    - Seta cookie público (se marcado) para facilitar o fluxo do cliente.
    """
    # sliding dd_token
    token = getattr(g, "_refresh_cookie_token", None)
    if token:
        secure_flag = (request.is_secure or (request.headers.get("X-Forwarded-Proto", "").split(",")[0].lower() == "https"))
        resp.set_cookie("dd_token", token, max_age=INATIVIDADE_MIN * 60, path="/",
                        secure=secure_flag, httponly=True, samesite="Lax")

    # cookie público do ref (somente se veio na URL e PUBLIC_SAVE_COOKIE=1)
    pub_ref = getattr(g, "_set_public_ref_cookie", None)
    if pub_ref:
        resp.set_cookie(PUBLIC_REF_COOKIE, pub_ref, max_age=REF_LINK_TTL_DAYS * 24 * 3600,
                        path="/", secure=False, httponly=False, samesite="Lax")
    return resp


# =============================================================================
# Endpoints utilitários de geração de link
# =============================================================================

@ref_owner_bp.get("/__ref/share")
def generate_public_share_link():
    """
    Gera URL PÚBLICA bonitinha para compartilhar com o cliente:
        https://seu-dominio.com/?aid=ID&by=nome-do-admin
    Requer que o admin esteja autenticado (token) — por segurança.
    (Esta rota está listada como pública apenas para simplificar registro;
     se preferir, remova dos prefixes públicos para obrigar token aqui.)
    """
    # aceitar token via cookie/bearer/url (se decidir não manter como público)
    cookie_token = request.cookies.get("dd_token")
    token = cookie_token or _get_bearer() or _get_url_token()
    info = _validar_token_db(token)
    if not info:
        return _json(401, ok=False, error="auth_required")

    # carregar o ADM para pegar o nome real
    adm = _carregar_adm(int(info["user_id"]))
    if not adm:
        return _json(404, ok=False, error="admin_not_found")

    base = _mk_base_url()
    raw_path = request.args.get("path") or "/registration"
    if not raw_path.startswith("/"):
        raw_path = "/" + raw_path

    qs = build_public_share_query(aid=adm["id"], nome=adm["nome"])
    url = attach_or_replace_qs(f"{base}{raw_path}", qs)
    return jsonify(ok=True, url=url, params=qs)


@ref_owner_bp.get("/__ref/admin")
def generate_private_admin_link():
    """
    Gera URL PRIVADA (assinada) para uso do admin no painel:
        https://dominio/painel?...&aid=&by=&exp=&sig=
    Requer admin autenticado (dd_token).
    """
    cookie_token = request.cookies.get("dd_token")
    token = cookie_token or _get_bearer() or _get_url_token()
    info = _validar_token_db(token)
    if not info:
        return _json(401, ok=False, error="auth_required")

    adm = _carregar_adm(int(info["user_id"]))
    if not adm:
        return _json(404, ok=False, error="admin_not_found")

    base = _mk_base_url()
    raw_path = request.args.get("path") or "/"
    if not raw_path.startswith("/"):
        raw_path = "/" + raw_path

    params = build_ref_query(aid=adm["id"], by_name_or_slug=adm["nome"])
    url = attach_or_replace_qs(f"{base}{raw_path}", params)
    return jsonify(ok=True, url=url, params=params)


# =============================================================================
# Kwargs de dono (para usar nos INSERT/UPDATE)
# =============================================================================

def owner_kwargs() -> Dict[str, Any]:
    """
    Retorna os campos de owner a partir do contexto:
      g.adm_owner_id, g.adm_owner_nome, g.adm_owner_slug
    Nas rotas PÚBLICAS, isso vem da URL (?aid&?by) ou do cookie.
    Nas PRIVADAS, vem do link assinado + banco.
    """
    return {
        "adm_owner_id": getattr(g, "adm_owner_id", None),
        "adm_owner_nome": getattr(g, "adm_owner_nome", None),
        "adm_owner_slug": getattr(g, "adm_owner_slug", None),
    }


# =============================================================================
# Helpers extras (se quiser reaproveitar no login.py)
# =============================================================================

def slugify_nome_generico(nome: Optional[str]) -> str:
    return _slugify_nome(nome)

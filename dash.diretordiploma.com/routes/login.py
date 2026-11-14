# routes/login.py
import os
import hashlib
from urllib.parse import urlparse, urlencode, urlunparse, parse_qsl
from datetime import datetime, timedelta
from typing import Optional

from flask import Blueprint, request, render_template, redirect, session, current_app

# ==== Integração opcional com ref_owner ====
try:
    from routes.ref_owner import (
        build_ref_query,        # -> dict {aid, by, exp, sig}
        attach_or_replace_qs,   # -> string (URL com QS mesclada)
        _mk_base_url,           # -> esquema/host corretos (respeita proxy)
    )
    HAS_REF_OWNER = True
except Exception:
    HAS_REF_OWNER = False

    def build_ref_query(*_, **__):
        return {}

    def attach_or_replace_qs(url, params):
        if not params:
            return url
        u = urlparse(url)
        q = dict(parse_qsl(u.query, keep_blank_values=True))
        q.update({k: v for k, v in (params.items()) if v is not None})
        return urlunparse((u.scheme, u.netloc, u.path, u.params, urlencode(q), u.fragment))

    def _mk_base_url():
        return ""

login_bp = Blueprint("login", __name__, template_folder="../templates")

# ===== Wiring (DB) =====
_db_conn_callable = None


def init_login(db_conn_callable):
    global _db_conn_callable
    _db_conn_callable = db_conn_callable
    try:
        current_app.logger.info("LOGIN init_login() registrado com db_conn_callable=%r", db_conn_callable)
    except Exception:
        pass


def _db():
    assert _db_conn_callable, "init_login() não foi chamado com db_conn_callable"
    return _db_conn_callable()

# ===== Configs =====
INATIVIDADE_MIN = int(os.getenv("DD_INATIVIDADE_MIN", "30"))   # minutos (sliding window do cookie)
DEFAULT_TTL_DAYS = 0                                           # dias (expiração hard do token no BD)
LOGIN_TEMPLATE = os.getenv("LOGIN_TEMPLATE", "login.html")
COOKIE_DOMAIN = os.getenv("COOKIE_DOMAIN", None)               # opcional: ex. ".meudominio.com"
SESSION_COOKIE = os.getenv("SESSION_COOKIE_NAME", "session")   # só referência

# ===== Helpers =====

def _sanitizar_next(next_val: Optional[str]) -> str:
    if not next_val:
        return "/"
    pr = urlparse(next_val.strip())
    path = pr.path or "/"
    if not path.startswith("/"):
        return "/"
    qs = f"?{pr.query}" if pr.query else ""
    return f"{path}{qs}"


def _is_admin_api_path(p: str) -> bool:
    p = (p or "").lower()
    if not p.startswith("/admin/"):
        return False
    return ("/records/" in p) or p.endswith("/records/list") or p.endswith("/records/view")


def _normalizar_destino(next_path: str) -> str:
    """
    Garante que não vamos redirecionar pro endpoint de API,
    e padrão é sempre o painel /admin/registro.
    """
    if _is_admin_api_path(next_path):
        return "/admin/registro"
    if next_path.rstrip("/") == "/admin":
        return "/admin/registro"
    if next_path in ("/", "/registration"):
        return "/admin/registro"
    return next_path or "/admin/registro"


def _map_role_to_enum(app_role: str, is_super_admin: bool) -> str:
    """
    Converte papéis do app para os valores do ENUM da tabela:
      - super admin -> 'adm_geral'
      - admin comum -> 'adm_comum'
      - funcionário -> 'funcionario'
    """
    r = (app_role or "").strip().lower()
    if is_super_admin:
        return "adm_geral"
    if r in ("super_admin", "superadmin", "root"):
        return "adm_geral"
    if r in ("admin", "adm", "manager"):
        return "adm_comum"
    return "funcionario"


def _pegar_adm_por_email(email: str):
    conn = _db()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, nome, email, role, is_super_admin
                  FROM adms
                 WHERE email=%s
                 LIMIT 1
            """, (email,))
            row = cur.fetchone()
            try:
                current_app.logger.info(
                    "LOGIN_DB_LOOKUP email=%s found=%s",
                    email,
                    bool(row)
                )
            except Exception:
                pass
            return row
    finally:
        conn.close()


def _criar_token_persistente(user_id: int, role_enum: str, ttl_days: int = DEFAULT_TTL_DAYS) -> str:
    """
    Grava em permanecer_logado e retorna o token.
    Tabela:
      id (AI), user_id, role ENUM('adm_geral','adm_comum','funcionario'),
      token char(64), created_at ts default now, expires_at datetime, revoked tinyint(1),
      flask_first_seen datetime, flask_last_seen datetime
    """
    token = hashlib.sha256(os.urandom(32)).hexdigest()
    expires_at = datetime.utcnow() + timedelta(days=ttl_days)

    conn = _db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO permanecer_logado
                    (user_id, role, token, created_at, expires_at, revoked, flask_first_seen, flask_last_seen)
                VALUES
                    (%s, %s, %s, UTC_TIMESTAMP(), %s, 0, UTC_TIMESTAMP(), UTC_TIMESTAMP())
                """,
                (int(user_id), role_enum, token, expires_at.strftime("%Y-%m-%d %H:%M:%S")),
            )
        conn.commit()
    finally:
        conn.close()

    try:
        current_app.logger.info(
            "LOGIN_TOKEN_CREATED user_id=%s role=%s token_prefix=%s exp=%s",
            user_id, role_enum, token[:8], expires_at
        )
    except Exception:
        pass

    return token


def _set_cookie(resp, name: str, value: str, max_age: int):
    xf_proto = (request.headers.get("X-Forwarded-Proto", "").split(",")[0].lower())
    secure_flag = bool(request.is_secure or xf_proto == "https")
    try:
        current_app.logger.info(
            "LOGIN_SET_COOKIE name=%s value_prefix=%s max_age=%s secure=%s domain=%s",
            name, (value or "")[:8], max_age, secure_flag, COOKIE_DOMAIN
        )
    except Exception:
        pass

    resp.set_cookie(
        name, value,
        max_age=max_age,
        path="/",
        domain=COOKIE_DOMAIN or None,
        secure=secure_flag,     # em http local será False
        httponly=True,
        samesite="Lax",
    )

# ===== Rotas =====

@login_bp.get("/login")
def login_form():
    raw_next = request.args.get("next") or ""
    try:
        current_app.logger.info(
            "LOGIN_FORM_GET from=%s next_raw=%s",
            request.remote_addr, raw_next
        )
    except Exception:
        pass
    return render_template(LOGIN_TEMPLATE, next=raw_next)


@login_bp.post("/login")
def do_login():
    email = (request.form.get("email") or "").strip().lower()
    senha = (request.form.get("senha") or "")  # TODO: validar senha real/hashes
    raw_next = request.form.get("next") or request.args.get("next") or "/admin/registro"

    try:
        current_app.logger.info(
            "LOGIN_POST_ENTER ip=%s email=%s next_raw=%s",
            request.remote_addr, email, raw_next
        )
    except Exception:
        pass

    adm = _pegar_adm_por_email(email)
    if not adm:
        try:
            current_app.logger.warning(
                "LOGIN_FAIL_USER_NOT_FOUND email=%s", email
            )
        except Exception:
            pass
        return render_template(
            LOGIN_TEMPLATE,
            error="Usuário não encontrado",
            next=raw_next or ""
        ), 401

    # (aqui você poderia validar senha real; por enquanto, pulando)

    # Determina papel no ENUM da tabela
    db_role = (adm.get("role") or "").strip()
    is_super = int(adm.get("is_super_admin") or 0) == 1
    role_enum = _map_role_to_enum(db_role, is_super)

    user_id = int(adm["id"])

    try:
        current_app.logger.info(
            "LOGIN_USER_OK user_id=%s email=%s role_db=%s is_super=%s role_enum=%s",
            user_id, email, db_role, is_super, role_enum
        )
    except Exception:
        pass

    # Cria token persistente compatível com a sua tabela
    token = _criar_token_persistente(user_id, role_enum)

    # Sobe sessão Flask
    session.permanent = True
    session["adm"] = {
        "id": user_id,
        "nome": (adm.get("nome") or "").strip(),
        "role": role_enum
    }

    # Normaliza destino: nunca mandar direto pra /admin/records/*
    next_path = _sanitizar_next(raw_next)
    destino_path = _normalizar_destino(next_path)

    # Monta URL final com parâmetros de referência e dd_token
    base = _mk_base_url() if HAS_REF_OWNER else ""
    if HAS_REF_OWNER:
        ref_params = build_ref_query(
            aid=user_id,
            by_name_or_slug=str(user_id),
            ttl_days=DEFAULT_TTL_DAYS
        )
    else:
        ref_params = {}

    ref_params["dd_token"] = token
    destino_url_abs = attach_or_replace_qs(f"{base}{destino_path}", ref_params)

    try:
        current_app.logger.info(
            "LOGIN_REDIRECT user_id=%s destino_path=%s destino_url=%s has_ref_owner=%s",
            user_id, destino_path, destino_url_abs, HAS_REF_OWNER
        )
    except Exception:
        pass

    # Redireciona já setando o cookie dd_token
    resp = redirect(destino_url_abs, code=302)
    _set_cookie(resp, "dd_token", token, INATIVIDADE_MIN * 60)
    return resp


@login_bp.get("/logout")
def do_logout():
    token = request.cookies.get("dd_token")
    try:
        current_app.logger.info(
            "LOGOUT_ENTER token_present=%s token_prefix=%s",
            bool(token), (token or "")[:8]
        )
    except Exception:
        pass

    if token:
        conn = _db()
        try:
            with conn.cursor() as cur:
                cur.execute("UPDATE permanecer_logado SET revoked=1 WHERE token=%s", (token,))
            conn.commit()
        finally:
            conn.close()

    resp = redirect("/login")
    # limpa cookies
    resp.delete_cookie("dd_token", path="/", domain=COOKIE_DOMAIN or None)
    session.pop("adm", None)

    try:
        current_app.logger.info("LOGOUT_DONE")
    except Exception:
        pass

    return resp


# (Opcional) rota de diagnóstico rápida
@login_bp.get("/whoami")
def whoami():
    adm = session.get("adm")
    has_dd = bool(request.cookies.get("dd_token"))
    info = {
        "session_adm": adm or None,
        "has_dd_token_cookie": has_dd,
        "path": request.path
    }
    try:
        current_app.logger.info("LOGIN_WHOAMI %r", info)
    except Exception:
        pass
    return info

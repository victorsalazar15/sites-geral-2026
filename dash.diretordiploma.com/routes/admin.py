# routes/admin.py
import os
import re
import base64
import json
import datetime as dt
from decimal import Decimal
from typing import Callable, Any, Dict, List, Optional, Tuple

from flask import (
    Blueprint, request, jsonify, render_template, redirect,
    session, g, current_app, send_from_directory, abort
)

from werkzeug.utils import secure_filename
import uuid

admin_bp = Blueprint("admin", __name__)
_db_conn_factory: Optional[Callable[[], Any]] = None

INATIVIDADE_MIN = int(os.getenv("DD_INATIVIDADE_MIN", "30"))  # minutos
SAFE_NAME = re.compile(r"^[A-Za-z0-9_]+$")

# Campos exibidos na aba Geral (completo – inclui TUDO + o que tava faltando)
GERAL_FIELDS = [
    "nome_completo",
    "email",
    "telefone_e164",
    "tel_iso2",
    "tel_ddi",
    "pais",
    "country_name",
    "nome_curso",
    "data_nascimento",
    "sexo",
    "cidade_nascimento",
    "documento_tipo",
    "documento_valor",
    "orgao_emissor",
    "nome_pai",
    "nome_mae",
    "data_inicio",
    "data_fim_curso_superior",
    "cidade_fim_curso",
    "data_colecao_grau",
    "data_expedicao",
    "reconhecimento_mec_curso",
    "status_diploma",
    "instituto_secundaria",
    "data_fim_secundaria",
    "nome_instituicao",
    "endereco_instituicao",
    "reconhecimento_mec_instituicao",
    "codigo_consulta",
    "origem_form",
    "status",
    "processo_fases",               # ← ESSENCIAL – faltava pra salvar fase
    "passo_atual",                  # ← recomendado
    "adm_owner_id",
    "adm_owner_nome",
    "adm_owner_slug",
    "notas",                        # ← útil pra admin
    "criado_em",
    "atualizado_em",
]

# ======================================================================
# Wiring
# ======================================================================

def init_admin(db_conn_callable: Callable[[], Any], *_args, **_kw):
    """
    Chame isso UMA ÚNICA VEZ no app.py antes de registrar o blueprint.
    Exemplo em app.py:
        from routes.admin import admin_bp, init_admin
        init_admin(db_conn)
        app.register_blueprint(admin_bp, url_prefix="/admin")
    """
    global _db_conn_factory
    _db_conn_factory = db_conn_callable
    try:
        current_app.logger.info(
            "ADMIN init_admin() registrado com db_conn_callable=%r",
            db_conn_callable
        )
    except Exception:
        # Em caso de logger quebrado, não matar o app
        pass


def _conn():
    if not _db_conn_factory:
        raise RuntimeError("init_admin() não foi chamado antes de usar o blueprint /admin")
    return _db_conn_factory()

# ======================================================================
# Utils
# ======================================================================

def _ok(data=None, **kw):
    base = {"ok": True}
    if data is not None:
        base.update(data if isinstance(data, dict) else {"data": data})
    base.update(kw)
    return jsonify(base)


def _quote_ident(name: str) -> str:
    """
    Escapa nome de tabela/coluna (identificador) para usar em SQL dinâmico
    garantindo que só tenha [A-Za-z0-9_] e cercando com crase.
    """
    if not SAFE_NAME.match(name):
        raise ValueError(f"invalid identifier: {name!r}")
    return f"`{name}`"


def _parse_limit_offset(page: int, per: int) -> Tuple[int, int]:
    page = max(1, int(page or 1))
    per = max(1, min(200, int(per or 25)))
    return per, (page - 1) * per


def _row_to_json(row) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in row.items():
        if isinstance(v, dt.datetime):
            # Remove hora e devolve só YYYY-MM-DD
            out[k] = v.date().isoformat()
        elif isinstance(v, dt.date):
            out[k] = v.isoformat()
        elif isinstance(v, dt.time):
            out[k] = v.isoformat()
        elif isinstance(v, (bytes, bytearray, memoryview)):
            try:
                s = bytes(v).decode("utf-8", errors="strict")
                out[k] = s if len(s) <= 4096 else (s[:4096] + "…")
            except Exception:
                out[k] = "b64:" + base64.b64encode(bytes(v)).decode("ascii")
        elif isinstance(v, Decimal):
            out[k] = float(v)
        else:
            out[k] = v
    return out

# ======================================================================
# Sessão / Guard
# ======================================================================

def _is_api_request() -> bool:
    """
    Qualquer rota sob /admin/records é API. Ponto.
    NÃO depende de Accept, header, nada.
    """
    p = (request.path or "")
    is_api = p.startswith("/admin/records")
    try:
        current_app.logger.debug("IS_API_CHECK path=%s => %s", p, is_api)
    except Exception:
        pass
    return is_api


def _ensure_admin_session() -> bool:
    """
    Garante que g.adm_id esteja setado se o admin estiver autenticado.
    Usa a tabela permanecer_logado para validar o dd_token e reidratar a sessão.
    """
    try:
        current_app.logger.debug(
            "ENSURE_SESSION: início path=%s session_raw=%r",
            (request.path or ""),
            dict(session.get("adm") or {})
        )
    except Exception:
        pass

    # 0) sessão já ativa?
    adm = (session.get("adm") or {})
    if adm.get("id"):
        g.adm_id = int(adm["id"])
        try:
            current_app.logger.info(
                "ENSURE_SESSION: sessão já ativa adm_id=%s role=%s",
                g.adm_id,
                adm.get("role")
            )
        except Exception:
            pass
        return True

    # 1) token via cookie ou via querystring
    token = (request.cookies.get("dd_token") or "").strip()
    token_source = "cookie"
    if not token:
        token = (request.args.get("dd_token") or "").strip()
        token_source = "querystring" if token else "none"
        if token:
            g._dd_token_from_qs = token  # after_request vai setar cookie

    try:
        current_app.logger.info(
            "ENSURE_SESSION: token_source=%s has_token=%s",
            token_source,
            bool(token)
        )
    except Exception:
        pass

    if not token:
        return False

    # 2) valida no BD e reidrata sessão
    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, role, revoked, expires_at
                  FROM permanecer_logado
                 WHERE token=%s
                 LIMIT 1
                """,
                (token,)
            )
            row = cur.fetchone()
            if not row:
                try:
                    current_app.logger.info("ENSURE_SESSION: AUTH FAIL token não encontrado")
                except Exception:
                    pass
                return False

            if int(row.get("revoked") or 0) == 1:
                try:
                    current_app.logger.info(
                        "ENSURE_SESSION: AUTH FAIL token revogado user_id=%s",
                        row.get("user_id")
                    )
                except Exception:
                    pass
                return False

            exp = row.get("expires_at")
            if isinstance(exp, str):
                try:
                    exp = dt.datetime.fromisoformat(exp)
                except Exception:
                    exp = None
            if isinstance(exp, dt.datetime) and exp < dt.datetime.utcnow():
                try:
                    current_app.logger.info(
                        "ENSURE_SESSION: AUTH FAIL token expirado user_id=%s exp=%s",
                        row.get("user_id"),
                        exp
                    )
                except Exception:
                    pass
                return False

            # sobe sessão
            session.permanent = True
            session["adm"] = {
                "id": int(row["user_id"]),
                "role": (row.get("role") or "adm_comum"),
            }
            g.adm_id = int(row["user_id"])

            try:
                current_app.logger.info(
                    "ENSURE_SESSION: sessão criada via token user_id=%s role=%s",
                    g.adm_id,
                    row.get("role")
                )
            except Exception:
                pass

            # last_seen
            cur.execute(
                """
                UPDATE permanecer_logado
                   SET flask_last_seen = UTC_TIMESTAMP()
                 WHERE token = %s
                """,
                (token,)
            )
        conn.commit()
    except Exception as e:
        try:
            current_app.logger.exception("ENSURE_SESSION: erro ao validar token: %s", e)
        except Exception:
            pass
        return False
    finally:
        conn.close()

    g._dd_token_effective = token
    return True


@admin_bp.before_app_request
def _guard_admin_prefix():
    """
    Guard global para qualquer rota sob /admin.
    - Se tiver sessão ou token válido -> deixa passar.
    - Se não tiver auth:
        * Se for API (/admin/records/*) => 401 JSON.
        * Senão => 302 para /login?next=...
    """
    p = (request.path or "/")
    if not p.startswith("/admin"):
        return

    is_api = _is_api_request()
    has_sess = bool((session.get("adm") or {}).get("id"))
    has_cookie = bool(request.cookies.get("dd_token"))
    has_qs = bool(request.args.get("dd_token"))

    try:
        current_app.logger.info(
            "GUARD_ENTER path=%s is_api=%s has_session=%s has_cookie=%s has_qs=%s method=%s",
            p, is_api, has_sess, has_cookie, has_qs, request.method
        )
    except Exception:
        pass

    if _ensure_admin_session():
        try:
            current_app.logger.info(
                "GUARD_ALLOW path=%s is_api=%s adm_id=%s",
                p, is_api, getattr(g, "adm_id", None)
            )
        except Exception:
            pass
        return

    # Não autenticado:
    login_url = "/login"
    next_qs = request.full_path if request.query_string else request.path

    if is_api:
        try:
            current_app.logger.warning(
                "GUARD_DENY_API path=%s => 401 JSON auth_required (next=%s)",
                p, next_qs
            )
        except Exception:
            pass
        return jsonify(
            ok=False,
            error="auth_required",
            login=login_url,
            next=next_qs,
        ), 401

    try:
        current_app.logger.warning(
            "GUARD_REDIRECT_UI path=%s => 302 %s?next=%s",
            p, login_url, next_qs
        )
    except Exception:
        pass
    return redirect(f"{login_url}?next={next_qs}")


@admin_bp.after_app_request
def _refresh_dd_token(resp):
    """
    Sliding window para cookie dd_token.
    - Se o token foi validado nesta request, renova cookie.
    - Se veio via QS, grava agora.
    """
    try:
        p = (request.path or "")
        if not p.startswith("/admin"):
            return resp

        tok = (
            getattr(g, "_dd_token_effective", None)
            or request.cookies.get("dd_token")
            or getattr(g, "_dd_token_from_qs", None)
        )

        if tok:
            xf_proto = (request.headers.get("X-Forwarded-Proto", "").split(",")[0].lower())
            secure_flag = bool(request.is_secure or xf_proto == "https")

            current_app.logger.info(
                "DD_TOKEN_REFRESH path=%s token_prefix=%s secure=%s",
                p, tok[:8], secure_flag
            )

            resp.set_cookie(
                "dd_token",
                tok,
                max_age=INATIVIDADE_MIN * 60,
                path="/",
                secure=secure_flag,   # em localhost/http, False
                httponly=True,
                samesite="Lax",
            )
        else:
            current_app.logger.debug(
                "DD_TOKEN_REFRESH path=%s => nenhum token para renovar",
                p
            )
    except Exception as e:
        try:
            current_app.logger.exception("DD_TOKEN_REFRESH erro: %s", e)
        except Exception:
            pass
    return resp

# ======================================================================
# Metadados das Tabelas (escopo controlado)
# ======================================================================

SPEC_TABLES = [
    "dados_global",
    "dados_enderecos",
    "dados_uploads",
    "doc_br",
    "doc_co",
    "doc_ec",
    "doc_es",
    "doc_it",
    "doc_pe",
    "doc_pt",
    "doc_us",
    "processos",
    "processo_etapas",
    "rastreios",
]

LINK_COL = {
    "dados_global": "id",
    "processos": "dados_id",
    "processo_etapas": "processo_id",
    "rastreios": "dados_id",
    "dados_enderecos": "dados_id",
    "dados_uploads": "dados_id",
    "doc_br": "dados_id",
    "doc_co": "dados_id",
    "doc_ec": "dados_id",
    "doc_es": "dados_id",
    "doc_it": "dados_id",
    "doc_pe": "dados_id",
    "doc_pt": "dados_id",
    "doc_us": "dados_id",
}


def _ensure_spec_table(name: str):
    if not SAFE_NAME.match(name):
        return jsonify(ok=False, error="tabela inválida"), 400
    if name not in SPEC_TABLES:
        return jsonify(ok=False, error="tabela fora do escopo"), 403
    return None


def _get_pk(cur, table: str) -> Optional[str]:
    cur.execute(
        """
        SELECT k.COLUMN_NAME
          FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS t
          JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE k
            ON t.CONSTRAINT_NAME = k.CONSTRAINT_NAME
           AND t.TABLE_SCHEMA = DATABASE()
           AND k.TABLE_SCHEMA = DATABASE()
           AND t.TABLE_NAME   = k.TABLE_NAME
         WHERE t.TABLE_NAME=%s AND t.CONSTRAINT_TYPE='PRIMARY KEY'
         ORDER BY k.ORDINAL_POSITION
        """,
        (table,),
    )
    rows = cur.fetchall() or []
    pk = rows[0]["COLUMN_NAME"] if rows else None
    try:
        current_app.logger.debug("GET_PK table=%s pk=%s", table, pk)
    except Exception:
        pass
    return pk


def _get_columns(cur, table: str) -> List[Dict[str, Any]]:
    cur.execute(
        """
        SELECT COLUMN_NAME, DATA_TYPE, COLUMN_TYPE,
               IS_NULLABLE, COLUMN_DEFAULT, EXTRA
          FROM INFORMATION_SCHEMA.COLUMNS
         WHERE TABLE_SCHEMA = DATABASE()
           AND TABLE_NAME   = %s
         ORDER BY ORDINAL_POSITION
        """,
        (table,),
    )
    cols = cur.fetchall() or []
    try:
        current_app.logger.debug(
            "GET_COLUMNS table=%s cols=%s",
            table, [c["COLUMN_NAME"] for c in cols]
        )
    except Exception:
        pass
    return cols

# ======================================================================
# UI
# ======================================================================

@admin_bp.get("/")
def admin_home():
    try:
        current_app.logger.info("ADMIN_UI: /admin -> painel_registro.html")
    except Exception:
        pass
    return render_template("painel_registro.html")


@admin_bp.get("/registro")
def admin_registro_alias():
    try:
        current_app.logger.info(
            "ADMIN_UI: /admin/registro QS=%r",
            request.args.to_dict(flat=False)
        )
    except Exception:
        pass
    return render_template("painel_registro.html")

# ======================================================================
# APIs
# ======================================================================

@admin_bp.get("/records/list")
def records_list():
    """
    Lista paginada dos leads (dados_global), usada na coluna esquerda.
    Mantém leve, mas traz info suficiente pra exibir:
    - nome_completo
    - email
    - pais
    - documento_valor
    - nome_curso
    - status
    - adm_owner_nome
    - criado_em / atualizado_em
    """
    try:
        current_app.logger.info(
            "ADMIN_API_LIST_ENTER path=%s args=%r cookies_dd=%s session_adm=%r",
            request.path,
            request.args.to_dict(flat=True),
            bool(request.cookies.get("dd_token")),
            dict(session.get("adm") or {})
        )
    except Exception:
        pass

    q    = (request.args.get("q") or "").strip()
    page = int(request.args.get("page") or 1)
    per  = int(request.args.get("per") or 25)

    conn = _conn()
    rows: List[Dict[str, Any]] = []
    total = 0
    per_eff, off = _parse_limit_offset(page, per)
    try:
        with conn.cursor() as cur:
            where = "WHERE 1=1"
            params: List[Any] = []
            if q:
                like = f"%{q}%"
                # busca por nome, email, tel, doc, país, curso
                where += (
                    " AND (nome_completo LIKE %s"
                    "  OR email LIKE %s"
                    "  OR telefone_e164 LIKE %s"
                    "  OR documento_valor LIKE %s"
                    "  OR pais LIKE %s"
                    "  OR nome_curso LIKE %s)"
                )
                params += [like] * 6

            # total
            cur.execute(
                f"SELECT COUNT(*) AS n FROM `dados_global` {where}",
                params
            )
            total = int((cur.fetchone() or {}).get("n", 0))

            # linhas para exibição
            cur.execute(
                f"""
                SELECT
                    id,
                    nome_completo,
                    email,
                    telefone_e164,
                    tel_iso2,
                    tel_ddi,
                    pais,
                    country_name,
                    data_nascimento,
                    sexo,
                    cidade_nascimento,
                    documento_tipo,
                    documento_valor,
                    orgao_emissor,
                    nome_pai,
                    nome_mae,
                    nome_curso,
                    data_inicio,
                    data_fim_curso_superior,
                    cidade_fim_curso,
                    data_colecao_grau,
                    data_expedicao,
                    reconhecimento_mec_curso,
                    status_diploma,
                    instituto_secundaria,
                    data_fim_secundaria,
                    codigo_consulta,
                    origem_form,
                    criado_em,
                    atualizado_em,
                    status
                FROM `dados_global`
                {where}
                 ORDER BY criado_em DESC
                 LIMIT %s OFFSET %s
                """,
                params + [per_eff, off],
            )
            rows = [_row_to_json(r) for r in (cur.fetchall() or [])]
    except Exception as e:
        try:
            current_app.logger.exception("ADMIN_API_LIST_ERROR: %s", e)
        except Exception:
            pass
        return jsonify(ok=False, error="erro_listar", detail=str(e)), 500
    finally:
        conn.close()

    import math as _math
    pages = max(1, _math.ceil(total / per_eff)) if per_eff else 1

    try:
        current_app.logger.info(
            "ADMIN_API_LIST_OK page=%s per=%s total=%s rows=%s",
            page, per_eff, total, len(rows)
        )
    except Exception:
        pass

    return _ok({
        "table": "dados_global",
        "pk": "id",
        "page": page,
        "per": per_eff,
        "total": total,
        "pages": pages,
        "rows": rows,
    })


@admin_bp.get("/records/view/<dados_id>")
def records_view(dados_id: str):
    """
    Carrega TUDO daquele aluno (lead) em formato organizado por tabela,
    para as abas do painel:
      - dados_global           (Geral + Meta)
      - dados_enderecos        (Contato)
      - doc_*                  (Documentos)
      - processos              (Processos)
      - processo_etapas        (Etapas)
      - dados_uploads          (Uploads)
      - rastreios              (Rastreio)
    """
    try:
        current_app.logger.info(
            "ADMIN_API_VIEW_ENTER dados_id=%s cookies_dd=%s session_adm=%r",
            dados_id,
            bool(request.cookies.get("dd_token")),
            dict(session.get("adm") or {})
        )
    except Exception:
        pass

    conn = _conn()
    try:
        with conn.cursor() as cur:
            # lead principal
            cur.execute(
                "SELECT * FROM `dados_global` WHERE `id`=%s",
                (dados_id,)
            )
            lead = cur.fetchone()
            if not lead:
                try:
                    current_app.logger.warning(
                        "ADMIN_API_VIEW_NOT_FOUND dados_id=%s",
                        dados_id
                    )
                except Exception:
                    pass
                return jsonify(ok=False, error="aluno não encontrado"), 404

            blocks: Dict[str, List[Dict[str, Any]]] = {}
            pkmap: Dict[str, Optional[str]] = {}

            # Tabelas diretamente ligadas por dados_id (ou similar)
            direct = [
                t for t in SPEC_TABLES
                if t not in ("dados_global", "processos", "processo_etapas")
            ]
            for t in direct:
                link = LINK_COL.get(t, "dados_id")
                pkmap[t] = _get_pk(cur, t)
                try:
                    cur.execute(
                        f"SELECT * FROM `{t}` WHERE `{link}`=%s ORDER BY 1 DESC",
                        (dados_id,)
                    )
                    rows = cur.fetchall() or []
                    blocks[t] = [_row_to_json(r) for r in rows]
                    current_app.logger.info(
                        "ADMIN_API_VIEW_BLOCK table=%s rows=%s",
                        t, len(rows)
                    )
                except Exception as e:
                    blocks[t] = []
                    try:
                        current_app.logger.exception(
                            "ADMIN_API_VIEW_BLOCK_ERROR table=%s err=%s",
                            t, e
                        )
                    except Exception:
                        pass

            # dados_global em si
            pkmap["dados_global"] = _get_pk(cur, "dados_global")
            lead_json = _row_to_json(lead)
            
            # Mantém o filtro para a aba Geral, mas FORÇA o id a sempre vir
            filtered = {k: lead_json.get(k) for k in GERAL_FIELDS if k in lead_json}
            filtered["id"] = lead_json.get("id")  # ← ESSA LINHA RESOLVE TUDO
            
            blocks["dados_global"] = [filtered]

            # processos
            try:
                cur.execute(
                    """
                    SELECT *
                      FROM `processos`
                     WHERE `dados_id`=%s
                     ORDER BY criado_em DESC
                    """,
                    (dados_id,)
                )
                processos = cur.fetchall() or []
                pkmap["processos"] = _get_pk(cur, "processos")
                blocks["processos"] = [_row_to_json(r) for r in processos]
                current_app.logger.info(
                    "ADMIN_API_VIEW_PROC dados_id=%s n_proc=%s",
                    dados_id, len(processos)
                )
            except Exception as e:
                processos = []
                blocks["processos"] = []
                try:
                    current_app.logger.exception(
                        "ADMIN_API_VIEW_PROC_ERROR dados_id=%s err=%s",
                        dados_id, e
                    )
                except Exception:
                    pass

            # etapas dos processos
            pkmap["processo_etapas"] = _get_pk(cur, "processo_etapas")
            if processos:
                try:
                    pids = [p["id"] for p in processos]
                    fmt = ",".join(["%s"] * len(pids))
                    cur.execute(
                        f"""
                        SELECT *
                          FROM `processo_etapas`
                         WHERE `processo_id` IN ({fmt})
                         ORDER BY processo_id ASC, ordem ASC
                        """,
                        tuple(pids),
                    )
                    rows = cur.fetchall() or []
                    blocks["processo_etapas"] = [
                        _row_to_json(r) for r in rows
                    ]
                    current_app.logger.info(
                        "ADMIN_API_VIEW_STEPS dados_id=%s n_steps=%s",
                        dados_id, len(rows)
                    )
                except Exception as e:
                    blocks["processo_etapas"] = []
                    try:
                        current_app.logger.exception(
                            "ADMIN_API_VIEW_STEPS_ERROR dados_id=%s err=%s",
                            dados_id, e
                        )
                    except Exception:
                        pass
            else:
                blocks["processo_etapas"] = []
    except Exception as e:
        try:
            current_app.logger.exception(
                "ADMIN_API_VIEW_FATAL dados_id=%s err=%s",
                dados_id, e
            )
        except Exception:
            pass
        return jsonify(ok=False, error="erro_view", detail=str(e)), 500
    finally:
        conn.close()

    try:
        current_app.logger.info(
            "ADMIN_API_VIEW_OK dados_id=%s tables=%s",
            dados_id, list(blocks.keys())
        )
    except Exception:
        pass

    return _ok({
        "dados_id": dados_id,
        "tables": list(blocks.keys()),
        "pkmap": pkmap,
        "blocks": blocks,
    })


@admin_bp.patch("/records/table/<table>/<pkval>")
def records_update(table: str, pkval: str):
    """
    Atualiza QUALQUER tabela do SPEC_TABLES, dado o pk.
    Payload: { campo1: valor1, campo2: valor2, ... }
    """
    raw_body = request.get_data(as_text=True)
    try:
        current_app.logger.info(
            "ADMIN_API_UPDATE_ENTER table=%s pkval=%s payload_raw=%s",
            table, pkval, raw_body
        )
    except Exception:
        pass

    bad = _ensure_spec_table(table)
    if bad:
        try:
            current_app.logger.warning(
                "ADMIN_API_UPDATE_TABLE_BAD table=%s",
                table
            )
        except Exception:
            pass
        return bad

    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify(ok=False, error="json inválido"), 400

    conn = _conn()
    try:
        with conn.cursor() as cur:
            pk = _get_pk(cur, table)
            if not pk:
                return jsonify(ok=False, error="tabela sem PK simples"), 400

            cols = _get_columns(cur, table)
            allowed = {c["COLUMN_NAME"] for c in cols if c["COLUMN_NAME"] != pk}
            data = {k: v for k, v in payload.items() if k in allowed}
            if not data:
                return jsonify(ok=False, error="nada para atualizar"), 400

            sets = ",".join(f"{_quote_ident(k)}=%s" for k in data.keys())
            sql = (
                f"UPDATE {_quote_ident(table)} "
                f"SET {sets} "
                f"WHERE {_quote_ident(pk)}=%s"
            )
            date_fields = {
                'data_nascimento', 'data_inicio', 'data_fim_curso_superior',
                'data_colecao_grau', 'data_expedicao', 'data_fim_secundaria'
                # adicione aqui outros campos DATE/DATETIME se houver
            }
            
            params = []
            for key, val in data.items():
                if key in date_fields and val in ('', None):
                    params.append(None)  # vira NULL no banco
                else:
                    params.append(val)
            params.append(pkval)

            try:
                current_app.logger.info(
                    "ADMIN_API_UPDATE_SQL table=%s pk=%s sql=%s params=%r",
                    table, pkval, sql, params
                )
            except Exception:
                pass

            cur.execute(sql, params)
        conn.commit()
    except Exception as e:
        try:
            current_app.logger.exception(
                "ADMIN_API_UPDATE_ERROR table=%s pkval=%s err=%s",
                table, pkval, e
            )
        except Exception:
            pass
        return jsonify(ok=False, error="erro_update", detail=str(e)), 500
    finally:
        conn.close()

    try:
        current_app.logger.info(
            "ADMIN_API_UPDATE_OK table=%s pkval=%s cols=%s",
            table, pkval, list(payload.keys())
        )
    except Exception:
        pass

    return _ok({"updated": True})


@admin_bp.delete("/records/table/<table>/<pkval>")
def records_delete(table: str, pkval: str):
    """
    Delete genérico por tabela/PK, limitado ao SPEC_TABLES.
    """
    try:
        current_app.logger.info(
            "ADMIN_API_DELETE_ENTER table=%s pkval=%s",
            table, pkval
        )
    except Exception:
        pass

    bad = _ensure_spec_table(table)
    if bad:
        try:
            current_app.logger.warning(
                "ADMIN_API_DELETE_TABLE_BAD table=%s",
                table
            )
        except Exception:
            pass
        return bad

    conn = _conn()
    try:
        with conn.cursor() as cur:
            pk = _get_pk(cur, table)
            if not pk:
                return jsonify(ok=False, error="tabela sem PK simples"), 400
            sql = (
                f"DELETE FROM {_quote_ident(table)} "
                f"WHERE {_quote_ident(pk)}=%s"
            )
            try:
                current_app.logger.info(
                    "ADMIN_API_DELETE_SQL table=%s pk=%s sql=%s",
                    table, pkval, sql
                )
            except Exception:
                pass
            cur.execute(sql, (pkval,))
        conn.commit()
    except Exception as e:
        try:
            current_app.logger.exception(
                "ADMIN_API_DELETE_ERROR table=%s pkval=%s err=%s",
                table, pkval, e
            )
        except Exception:
            pass
        return jsonify(ok=False, error="erro_delete", detail=str(e)), 500
    finally:
        conn.close()

    try:
        current_app.logger.info(
            "ADMIN_API_DELETE_OK table=%s pkval=%s",
            table, pkval
        )
    except Exception:
        pass

    return _ok({"deleted": True})

# ======================================================================
# Diagnóstico
# ======================================================================

@admin_bp.get("/_whoami")
def admin_whoami():
    info = {
        "session_adm": dict(session.get("adm") or {}),
        "cookie_dd_token": request.cookies.get("dd_token"),
        "qs_dd_token": request.args.get("dd_token"),
        "path": request.path,
        "is_api": _is_api_request(),
        "remote_addr": request.remote_addr,
        "user_agent": request.headers.get("User-Agent"),
    }
    try:
        current_app.logger.info("ADMIN_WHOAMI %r", info)
    except Exception:
        pass
    return jsonify(ok=True, **info)


@admin_bp.get("/_check_token")
def admin_check_token():
    tok = request.cookies.get("dd_token") or request.args.get("dd_token")
    try:
        current_app.logger.info(
            "ADMIN_CHECK_TOKEN_ENTER token_present=%s",
            bool(tok)
        )
    except Exception:
        pass

    if not tok:
        return jsonify(ok=False, error="sem token em cookie ou query"), 400

    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, role, revoked, expires_at,
                       flask_first_seen, flask_last_seen
                  FROM permanecer_logado
                 WHERE token=%s
                 LIMIT 1
                """,
                (tok,),
            )
            row = cur.fetchone()
    except Exception as e:
        try:
            current_app.logger.exception(
                "ADMIN_CHECK_TOKEN_DB_ERROR err=%s",
                e
            )
        except Exception:
            pass
        return jsonify(ok=False, error="erro_check_token", detail=str(e)), 500
    finally:
        conn.close()

    if not row:
        try:
            current_app.logger.info(
                "ADMIN_CHECK_TOKEN_NOT_FOUND token_prefix=%s",
                tok[:8]
            )
        except Exception:
            pass
        return jsonify(ok=False, error="token não encontrado"), 404

    status = "ok"
    exp = row.get("expires_at")

    if int(row.get("revoked") or 0) == 1:
        status = "revogado"
    else:
        if isinstance(exp, str):
            try:
                exp = dt.datetime.fromisoformat(exp)
            except Exception:
                exp = None
        if isinstance(exp, dt.datetime) and exp < dt.datetime.utcnow():
            status = "expirado"

    try:
        current_app.logger.info(
            "ADMIN_CHECK_TOKEN_OK status=%s user_id=%s role=%s exp=%s",
            status, row.get("user_id"), row.get("role"), exp
        )
    except Exception:
        pass

    return jsonify(ok=True, status=status, token=tok, row=row)


# ======================================================================
# Upload de Documentos
# ======================================================================
DOC_COLUMNS = ["arquivo_diploma", "arquivo_historico", "arquivo_declaracao", "arquivo_xml"]
MAX_DOC_BYTES = 8 * 1024 * 1024  # 8 MB

# Assinatura (magic bytes) -> extensão real. Extensão do arquivo é SEMPRE
# derivada do conteúdo, nunca do nome enviado pelo cliente (evita upload de
# webshell disfarçado com extensão .pdf/.jpg mas conteúdo executável).
_DOC_SIGNATURES = (
    (b"%PDF-", "pdf"),
    (b"\xff\xd8\xff", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
)


def _sniff_doc_ext(head: bytes) -> Optional[str]:
    for sig, ext in _DOC_SIGNATURES:
        if head.startswith(sig):
            return ext
    return None


@admin_bp.post("/upload/<dados_id>")
def upload_document(dados_id):
    if not _ensure_admin_session():
        return jsonify(ok=False, error="auth_required"), 401

    column = request.form.get("column")
    if not column or column not in DOC_COLUMNS:
        return jsonify(ok=False, error="coluna inválida"), 400

    if "file" not in request.files:
        return jsonify(ok=False, error="nenhum arquivo enviado"), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify(ok=False, error="nome de arquivo inválido"), 400

    # dados_id precisa existir de verdade — sem isso, não salva nada em disco.
    # (era assim que os arquivos "sem-codigo_*.php" apareciam: qualquer
    # dados_id, válido ou não, gravava o arquivo antes de qualquer checagem.)
    codigo = None
    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT codigo_consulta FROM dados_global WHERE id = %s", (dados_id,))
            row = cur.fetchone()
            if not row:
                return jsonify(ok=False, error="aluno não encontrado"), 404
            codigo = row["codigo_consulta"] or dados_id
    finally:
        conn.close()

    head = file.stream.read(16)
    file.stream.seek(0, os.SEEK_END)
    size = file.stream.tell()
    file.stream.seek(0)

    if size > MAX_DOC_BYTES:
        return jsonify(ok=False, error="arquivo grande demais (máx. 8 MB)"), 400

    ext = _sniff_doc_ext(head)
    if not ext:
        return jsonify(ok=False, error="formato inválido — envie PDF, JPG ou PNG"), 400

    # Monta nome padrão: codigo_tipo.ext (extensão real, não a enviada pelo cliente)
    tipo = column.replace("arquivo_", "")
    safe_filename = secure_filename(f"{codigo}_{tipo}.{ext}")

    # Salva o arquivo
    upload_dir = os.path.join(current_app.root_path, "static/uploads")
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, safe_filename)
    file.save(file_path)

    # URL pública para o frontend
    public_path = f"/static/uploads/{safe_filename}"

    # Atualiza no banco
    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE dados_global SET `{column}` = %s, atualizado_em = UTC_TIMESTAMP() WHERE id = %s",
                (public_path, dados_id)
            )
        conn.commit()
        return jsonify(ok=True, message="Upload concluído", path=public_path)
    except Exception as e:
        current_app.logger.exception("Erro ao atualizar coluna")
        # Reverte o arquivo salvo em disco já que o UPDATE falhou
        try:
            os.remove(file_path)
        except Exception:
            pass
        return jsonify(ok=False, error=str(e)), 500
    finally:
        conn.close()


@admin_bp.get("/upload/<dados_id>/<column>")
def view_document(dados_id, column):
    """
    Serve o documento anexado (usado pelos links 'Baixar' e pelo preview
    em iframe/img no painel_registro.html).
    """
    if not _ensure_admin_session():
        return jsonify(ok=False, error="auth_required"), 401

    if column not in DOC_COLUMNS:
        return jsonify(ok=False, error="coluna inválida"), 400

    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute(f"SELECT `{column}` AS path FROM dados_global WHERE id = %s", (dados_id,))
            row = cur.fetchone()
    finally:
        conn.close()

    path = row and row.get("path")
    if not path:
        abort(404)

    filename = os.path.basename(path)
    upload_dir = os.path.join(current_app.root_path, "static/uploads")
    return send_from_directory(upload_dir, filename)

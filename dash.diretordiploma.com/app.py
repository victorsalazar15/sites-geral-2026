# app.py
import os
import io
import re
import uuid
import hashlib
import socket
import logging
import datetime as dt
from datetime import timedelta

from typing import Optional, Dict, Any, List, Tuple
from urllib.parse import quote

from flask import (
    Flask, request, jsonify, abort, render_template,
    session, redirect, url_for, g, send_file
)
from werkzeug.utils import secure_filename
import pymysql
import pymysql.cursors
import requests

# Blueprints/Init dos módulos
from routes import geo_bp, painel_bp, init_painel, ensure_painel_tables
from routes.admin import admin_bp, init_admin
from routes.login import login_bp, init_login

import routes.ref_owner as ro

# Dono/Referência
from routes.ref_owner import (
    ref_owner_bp, init_ref_owner, ensure_adm_owner_columns, owner_kwargs
)

# ===============================
# Logging
# ===============================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s"
)
log = logging.getLogger("coletor")

# ===============================
# Dependências opcionais
# ===============================
try:
    import user_agents as ua_lib
    HAS_UA_LIB = True
except Exception:
    HAS_UA_LIB = False

try:
    import phonenumbers
    from phonenumbers.phonenumberutil import NumberParseException
    HAS_PHONENUMBERS = True
except Exception:
    HAS_PHONENUMBERS = False

# ===============================
# Carregar .env (opcional, se existir)
# ===============================
try:
    if os.path.exists(".env"):
        from dotenv import load_dotenv  # type: ignore
        load_dotenv()
except Exception:
    pass  # segue sem .env

# ===============================
# Config de Banco — Local e VPS
# ===============================
LOCAL_DB_HOST = os.environ.get("LOCAL_DB_HOST", "127.0.0.1")
LOCAL_DB_PORT = int(os.environ.get("LOCAL_DB_PORT", "3306"))
LOCAL_DB_NAME = os.environ.get("LOCAL_DB_NAME", "scorpion")
LOCAL_DB_USER = os.environ.get("LOCAL_DB_USER", "root")
LOCAL_DB_PWD  = os.environ.get("LOCAL_DB_PWD", "")

VPS_DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
VPS_DB_PORT = int(os.environ.get("DB_PORT", "3306"))
VPS_DB_NAME = os.environ.get("DB_NAME", "comprardiploma_registros")
VPS_DB_USER = os.environ.get("DB_USER", "comprardiploma_registros")
VPS_DB_PWD  = os.environ.get("DB_PASSWORD", "Scorpion@247866")

ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "12345678")

def _mk_cfg(host, user, password, database, port):
    return {
        "host": host,
        "user": user,
        "password": password,
        "database": database,
        "port": port,
        "charset": "utf8mb4",
        "cursorclass": pymysql.cursors.DictCursor,
        "autocommit": False,
    }

FORCE_DB_TARGET = (os.environ.get("FORCE_DB_TARGET") or "").strip().lower()
# FORCE_DB_TARGET: "local" | "vps" | "" (auto)

def choose_db_cfg() -> Dict[str, Any]:
    if FORCE_DB_TARGET == "local":
        candidates = [_mk_cfg(LOCAL_DB_HOST, LOCAL_DB_USER, LOCAL_DB_PWD, LOCAL_DB_NAME, LOCAL_DB_PORT)]
    elif FORCE_DB_TARGET == "vps":
        candidates = [_mk_cfg(VPS_DB_HOST, VPS_DB_USER, VPS_DB_PWD, VPS_DB_NAME, VPS_DB_PORT)]
    else:
        candidates = [
            _mk_cfg(VPS_DB_HOST, VPS_DB_USER, VPS_DB_PWD, VPS_DB_NAME, VPS_DB_PORT),
            _mk_cfg(LOCAL_DB_HOST, LOCAL_DB_USER, LOCAL_DB_PWD, LOCAL_DB_NAME, LOCAL_DB_PORT),
        ]

    last_err = None
    for cfg in candidates:
        try:
            conn = pymysql.connect(**cfg)
            conn.close()
            log.info(f"DB connected: {cfg['host']}:{cfg['port']}/{cfg['database']}")
            return cfg
        except Exception as e:
            last_err = e
            log.warning(f"DB candidate failed {cfg['host']}:{cfg['port']}/{cfg['database']}: {e}")
    raise RuntimeError(f"Unable to connect to any DB candidate: {last_err}")

DB_CFG = choose_db_cfg()

def db_conn():
    return pymysql.connect(**DB_CFG)

# ===============================
# Uploads
# ===============================
UPLOAD_DIR = os.environ.get("UPLOAD_DIR", os.path.join(os.getcwd(), "uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)
ALLOWED_MIME = {"image/jpeg", "image/png", "application/pdf"}
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", str(8 * 1024 * 1024)))  # 8 MB

# ===============================
# Geo
# ===============================
GEO_PROVIDER = os.environ.get("GEO_PROVIDER", "ipapi")  # "ipapi" (ip-api.com), "none"
GEO_TIMEOUT = float(os.environ.get("GEO_TIMEOUT", "3.0"))

# ===============================
# App / Blueprints
# ===============================
app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = os.environ.get("SECRET_KEY", "dev-key")
app.permanent_session_lifetime = timedelta(
    minutes=int(os.getenv("DD_INATIVIDADE_MIN", "30"))
)

# ---- Inits que dependem de DB (uma vez só)
init_painel(db_conn)                  # injeta factory no módulo painel
ensure_painel_tables(db_conn)         # cria/garante tabelas do painel

# Admin (usa DB também)
init_admin(db_conn_callable=db_conn, admin_token=ADMIN_TOKEN, allow_sql=False)

# ---- Login precisa existir antes do ref_owner
ro.REF_LOGIN_URL = "/login"           # defina ANTES de init_ref_owner
init_login(db_conn)
app.register_blueprint(login_bp)      # rota /login disponível

# ---- Blueprints públicos
app.register_blueprint(geo_bp)
app.register_blueprint(painel_bp, url_prefix="/painel")

# ---- Dono / referência (depende de login já disponível)
# Inclui rotas do painel que precisam responder JSON/HTML sem exigir dd_token
PUBLIC_REFS = tuple(list(ro.DEFAULT_PUBLIC_PREFIXES) + [
    "/painel/ui",        # 👈 LIBERA A UI DO PAINEL
    "/painel/login",     # GET e POST usados pelo painel.js
    "/painel/processo",  # prefixo dos GETs de detalhes (/painel/processo/<id>)
    "/painel/processo/", # versão com / para garantir
    "/painel/rastreio",  # endpoint de rastreio
])

init_ref_owner(db_conn_callable=db_conn, public_prefixes=PUBLIC_REFS)
app.register_blueprint(ref_owner_bp)

# ---- Admin UI/API
app.register_blueprint(admin_bp, url_prefix="/admin")

# ---- Ajustes de schema do "dono" (1x)
with db_conn() as _c:
    ensure_adm_owner_columns(_c)

# ===============================
# Regras de proteção e REF na HOME
# ===============================
REF_PARAM = os.environ.get("REF_PARAM", "ref")
LOGIN_URL = os.environ.get("LOGIN_URL", "/login")

def _append_ref(url: str, ref_value: str) -> str:
    from urllib.parse import urlencode, urlparse, parse_qsl, urlunparse
    u = urlparse(url)
    q = dict(parse_qsl(u.query, keep_blank_values=True))
    q[REF_PARAM] = ref_value
    new_q = urlencode(q)
    return urlunparse((u.scheme, u.netloc, u.path, u.params, new_q, u.fragment))

# Slug robusto para nome exibido no login; útil para montar session["adm"]["slug"]. ===================================
def _slugify_nome(nome: str) -> str:
    import re, unicodedata
    s = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s or None

# ============================ Lógicas antes de cada requisição ==============================
# --- Guard global com whitelist para rotas públicas (painel, login, assets)
PUBLIC_PREFIXES = (
    '/static/', '/favicon.ico',
    '/health',
    '/login',           # página de login
    '/detect_ip',       # utilitário
    '/painel/ui',       # página do painel
    '/painel/login',    # API pública do painel (GET/POST)
    '/painel/processo', # se você tiver endpoints de leitura
    '/painel/rastreio', # idem
)

# --- Guard global com whitelist para rotas públicas (ref_owner) ---
@app.before_request
def _guard_public_whitelist():
    p = (request.path or '/')

    # LOG pra ver TUDO que esse guard tá pegando
    try:
        log.info("GLOBAL_GUARD_ENTER path=%s method=%s", p, request.method)
    except Exception:
        pass

    # *** NOVO: qualquer /admin quem cuida é o guard do admin_bp ***
    if p.startswith("/admin"):
        try:
            log.info("GLOBAL_GUARD_SKIP_ADMIN path=%s", p)
        except Exception:
            pass
        return None

    # libera o que for público
    if any(p.startswith(pref) for pref in PUBLIC_PREFIXES):
        try:
            log.info("GLOBAL_GUARD_ALLOW_PUBLIC path=%s", p)
        except Exception:
            pass
        return None

    # já autenticado por sessão ou pelo owner do ref_owner? segue
    if session_is_adm() or getattr(g, "adm_owner_id", None):
        try:
            log.info("GLOBAL_GUARD_ALLOW_SESSION path=%s", p)
        except Exception:
            pass
        return None

    # --- quer JSON MESMO? (fetch/api) ---
    wants_json = (
        request.is_json
        or (request.headers.get('X-Requested-With') == 'XMLHttpRequest')
        or (
            request.accept_mimetypes
            and request.accept_mimetypes.best == 'application/json'
            and request.accept_mimetypes['application/json'] >
                request.accept_mimetypes.get('text/html', 0)
        )
    )

    try:
        log.info("GLOBAL_GUARD_DECIDE path=%s wants_json=%s", p, wants_json)
    except Exception:
        pass

    if wants_json:
        # API genérica do sistema principal (não /admin)
        try:
            log.warning("GLOBAL_GUARD_API_AUTH_REQUIRED path=%s", p)
        except Exception:
            pass
        return jsonify(ok=False, error="auth_required", login=ro.REF_LOGIN_URL), 401

    # navegação normal -> redireciona para login **preservando o next**
    full = request.full_path if request.query_string else request.path
    try:
        log.warning("GLOBAL_GUARD_REDIRECT_LOGIN path=%s next=%s", p, full)
    except Exception:
        pass
    return redirect(f"{ro.REF_LOGIN_URL}?next={quote(full)}")

# ===============================
# Helpers gerais
# ===============================
def new_uuid() -> str:
    return str(uuid.uuid4())

def now_utc() -> dt.datetime:
    return dt.datetime.utcnow()

def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def hash_email_for_google(email: str) -> str:
    e = (email or "").strip().lower().encode("utf-8")
    return hashlib.sha256(e).hexdigest()

def hash_phone_for_google(phone_e164: str) -> str:
    digits = "".join(ch for ch in (phone_e164 or "") if ch.isdigit())
    return hashlib.sha256(digits.encode("utf-8")).hexdigest()

def normalize_email(email: str) -> str:
    return (email or "").strip().lower()

def normalize_phone(raw_phone: str, country_hint: Optional[str]) -> str:
    if not raw_phone:
        return raw_phone
    if HAS_PHONENUMBERS:
        region = (country_hint or "").upper() or None
        try:
            pn = phonenumbers.parse(raw_phone, region)
            if not phonenumbers.is_valid_number(pn):
                return raw_phone
            return phonenumbers.format_number(pn, phonenumbers.PhoneNumberFormat.E164)
        except NumberParseException:
            return raw_phone
    return re.sub(r"[^\d\+]", "", raw_phone)

def get_client_ip() -> str:
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.remote_addr or ""

def geoip_lookup(ip: str) -> Dict[str, Any]:
    if GEO_PROVIDER == "none" or not ip:
        return {}
    try:
        url = f"http://ip-api.com/json/{ip}?fields=status,country,countryCode,regionName,city,lat,lon,timezone,isp,org,query,message"
        r = requests.get(url, timeout=GEO_TIMEOUT)
        if r.status_code != 200:
            return {}
        data = r.json()
        if data.get("status") != "success":
            return {}
        return {
            "ip_raw": data.get("query"),
            "ip_country_name": data.get("country"),
            "ip_detected_country": data.get("countryCode"),
            "ip_region": data.get("regionName"),
            "ip_city": data.get("city"),
            "ip_lat": data.get("lat"),
            "ip_lon": data.get("lon"),
            "ip_timezone": data.get("timezone"),
            "ip_isp": data.get("isp"),
            "ip_organization": data.get("org"),
        }
    except Exception as e:
        log.warning(f"geoip error: {e}")
        return {}

def parse_user_agent(ua: str) -> Dict[str, Any]:
    if not ua:
        return {}
    if HAS_UA_LIB:
        parsed = ua_lib.parse(ua)
        return {
            "ua_raw": ua,
            "device_brand": getattr(parsed.device, "brand", None),
            "device_model": getattr(parsed.device, "model", None),
            "os_name": parsed.os.family,
            "os_version": parsed.os.version_string,
            "browser_name": parsed.browser.family,
            "browser_version": parsed.browser.version_string,
            "is_mobile": parsed.is_mobile,
            "is_tablet": parsed.is_tablet,
            "is_pc": parsed.is_pc,
            "is_bot": parsed.is_bot,
        }
    info = {
        "ua_raw": ua,
        "device_brand": None,
        "device_model": None,
        "os_name": None,
        "os_version": None,
        "browser_name": None,
        "browser_version": None,
        "is_mobile": "Mobile" in ua or "Android" in ua or "iPhone" in ua,
        "is_tablet": "iPad" in ua or "Tablet" in ua,
        "is_pc": "Windows" in ua or "Macintosh" in ua or "X11" in ua or "Linux" in ua,
        "is_bot": "bot" in ua.lower()
    }
    m = re.search(r"(Chrome|Edg|Firefox|Safari|OPR|Opera|MSIE|Trident)\/?([\d\.]+)?", ua)
    if m:
        name = m.group(1)
        ver = m.group(2)
        if name == "Edg": name = "Edge"
        if name in ("Trident", "MSIE"): name = "IE"
        if name == "OPR": name = "Opera"
        info["browser_name"] = name
        info["browser_version"] = ver
    if "Windows NT" in ua: info["os_name"] = "Windows"
    elif "Android" in ua: info["os_name"] = "Android"
    elif "iPhone" in ua or "iPad" in ua: info["os_name"] = "iOS"
    elif "Mac OS X" in ua: info["os_name"] = "macOS"
    elif "Linux" in ua: info["os_name"] = "Linux"
    return info

def inet_to_bin(ip: str) -> Optional[bytes]:
    if not ip:
        return None
    try:
        return socket.inet_pton(socket.AF_INET, ip)
    except OSError:
        try:
            return socket.inet_pton(socket.AF_INET6, ip)
        except OSError:
            return None

def clamp_str(s: Optional[str], maxlen: int) -> Optional[str]:
    if s is None:
        return None
    return str(s)[:maxlen]

def require_json():
    if not request.is_json:
        abort(415, description="expected application/json")

# ============================= Sessão ADM ================================
def session_is_adm() -> bool:
    try:
        adm = session.get("adm") or {}
        return bool(adm.get("id"))
    except Exception:
        return False

def require_owner_or_admin():
    """
    Levanta 403 se não houver ADM logado nem owner resolvido pelo ref_owner.
    """
    if getattr(g, "adm_owner_id", None):
        return
    if session_is_adm():
        return
    abort(403, description="owner_missing")

# ===============================
# Esquema / Tabelas / Colunas
# ===============================
def exec_many(conn, statements: List[str]):
    with conn.cursor() as cur:
        for s in statements:
            if s.strip():
                cur.execute(s)

def table_exists(conn, table: str) -> bool:
    with conn.cursor() as cur:
        cur.execute("""
            SELECT COUNT(*) AS n
              FROM information_schema.tables
             WHERE table_schema=%s AND table_name=%s
        """, (DB_CFG["database"], table))
        r = cur.fetchone()
        return bool(r and r["n"] > 0)

def column_map(conn, table: str) -> Dict[str, Dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute("""
            SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT
              FROM information_schema.COLUMNS
             WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s
        """, (DB_CFG["database"], table))
        rows = cur.fetchall() or []
        return {r["COLUMN_NAME"]: r for r in rows}

def ensure_columns(conn, table: str, columns_sql: Dict[str, str]):
    if not table_exists(conn, table):
        return
    existing = column_map(conn, table)
    with conn.cursor() as cur:
        for col, stmt in columns_sql.items():
            if col not in existing:
                log.info(f"[DDL] Adding missing column {table}.{col}")
                cur.execute(stmt)

def ensure_indexes(conn, idx_checks: List[Tuple[str, str, str]]):
    with conn.cursor() as cur:
        for table, idx_name, idx_sql in idx_checks:
            cur.execute("""
                SELECT COUNT(1) AS n
                  FROM information_schema.statistics
                 WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND INDEX_NAME=%s
            """, (DB_CFG["database"], table, idx_name))
            r = cur.fetchone()
            if not r or r["n"] == 0:
                log.info(f"[DDL] Creating missing index {table}.{idx_name}")
                cur.execute(idx_sql)


def ensure_tables():
    conn = db_conn()
    try:

        # ==========================
        # TABELAS PRINCIPAIS
        # ==========================
        base = [

            # ---- dados_global ----
            """
            CREATE TABLE IF NOT EXISTS dados_global (
              id CHAR(36) PRIMARY KEY,
              criado_em DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
              atualizado_em DATETIME(6) NULL,

              pais CHAR(2) NOT NULL,
              country_name VARCHAR(191) NULL,
              email VARCHAR(320) NOT NULL,
              telefone_e164 VARCHAR(64) NOT NULL,

              gclid VARCHAR(255) NULL,
              utm_source VARCHAR(255) NULL,
              utm_medium VARCHAR(255) NULL,
              utm_campaign VARCHAR(255) NULL,
              utm_term VARCHAR(255) NULL,
              utm_content VARCHAR(255) NULL,

              nome_completo TEXT NULL,
              data_nascimento DATE NULL,
              cidade_nascimento VARCHAR(255) NULL,
              documento_tipo VARCHAR(32) NULL,
              documento_valor VARCHAR(64) NULL,
              orgao_emissor VARCHAR(255) NULL,
              nome_pai VARCHAR(255) NULL,
              nome_mae VARCHAR(255) NULL,
              nome_curso VARCHAR(255) NULL,
              data_fim_curso_superior DATE NULL,
              cidade_fim_curso VARCHAR(255) NULL,
              instituto_secundaria VARCHAR(255) NULL,
              data_fim_secundaria DATE NULL,

              ip_raw VARBINARY(16) NULL,
              ip_detected_country CHAR(2) NULL,
              ip_country_name VARCHAR(191) NULL,
              ip_city VARCHAR(191) NULL,
              ip_region VARCHAR(191) NULL,
              ip_lat DECIMAL(10,6) NULL,
              ip_lon DECIMAL(10,6) NULL,
              ip_timezone VARCHAR(64) NULL,
              ip_isp VARCHAR(191) NULL,
              ip_organization VARCHAR(191) NULL,

              ua_raw TEXT NULL,
              device_brand VARCHAR(191) NULL,
              device_model VARCHAR(191) NULL,
              os_name VARCHAR(64) NULL,
              os_version VARCHAR(64) NULL,
              browser_name VARCHAR(64) NULL,
              browser_version VARCHAR(64) NULL,
              is_mobile TINYINT(1) NULL,
              is_tablet TINYINT(1) NULL,
              is_pc TINYINT(1) NULL,
              is_bot TINYINT(1) NULL,

              consentimento TINYINT(1) NOT NULL DEFAULT 0,
              consent_timestamp DATETIME(6) NULL,
              status VARCHAR(32) NOT NULL DEFAULT 'rascunho',
              passo_atual INT NOT NULL DEFAULT 0,
              origem_form VARCHAR(191) NULL,
              notas JSON NULL,

              hash_email_sha256 CHAR(64) NULL,
              hash_phone_sha256 CHAR(64) NULL,

              processo_fases JSON NULL,       -- NOVA COLUNA AQUI ✔

              adm_owner_id INT NULL,
              adm_owner_nome VARCHAR(191) NULL,
              adm_owner_slug VARCHAR(191) NULL,
              INDEX idx_dg_owner (adm_owner_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,

            # ---- uploads ----
            """
            CREATE TABLE IF NOT EXISTS dados_uploads (
              id CHAR(36) PRIMARY KEY,
              dados_id CHAR(36) NOT NULL,
              tipo VARCHAR(32) NOT NULL,
              caminho TEXT NOT NULL,
              mime VARCHAR(64) NOT NULL,
              sha256_hex CHAR(64) NULL,
              tamanho_bytes BIGINT NULL,
              criado_em DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
              INDEX idx_du_dados (dados_id),
              CONSTRAINT fk_du_dados FOREIGN KEY (dados_id)
                REFERENCES dados_global(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,

            # ---- endereços ----
            """
            CREATE TABLE IF NOT EXISTS dados_enderecos (
              id CHAR(36) PRIMARY KEY,
              dados_id CHAR(36) NOT NULL,
              pais CHAR(2) NOT NULL,
              address_line1 VARCHAR(255) NOT NULL,
              address_number VARCHAR(32) NULL,
              address_line2 VARCHAR(255) NULL,
              postal_code VARCHAR(32) NOT NULL,
              city VARCHAR(191) NOT NULL,
              state_region VARCHAR(191) NOT NULL,
              province_code VARCHAR(64) NULL,
              latitude DECIMAL(10,6) NULL,
              longitude DECIMAL(10,6) NULL,
              criado_em DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
              INDEX idx_de_dados (dados_id),
              CONSTRAINT fk_de_dados FOREIGN KEY (dados_id)
                REFERENCES dados_global(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,

            # Trigger de atualização
            "DROP TRIGGER IF EXISTS trg_dados_global_bu;",
            """
            CREATE TRIGGER trg_dados_global_bu
            BEFORE UPDATE ON dados_global
            FOR EACH ROW
            SET NEW.atualizado_em = CURRENT_TIMESTAMP(6);
            """,
        ]

        exec_many(conn, base)

        # ==========================
        # ÍNDICES
        # ==========================
        ensure_indexes(conn, [
            ("dados_global", "idx_pais", "CREATE INDEX idx_pais ON dados_global(pais)"),
            ("dados_global", "idx_email", "CREATE INDEX idx_email ON dados_global(email)"),
            ("dados_global", "idx_doc", "CREATE INDEX idx_doc ON dados_global(documento_valor)"),
            ("dados_global", "idx_status", "CREATE INDEX idx_status ON dados_global(status)"),
            ("dados_global", "idx_created", "CREATE INDEX idx_created ON dados_global(criado_em)"),
        ])

        # ==========================
        # Colunas extras
        # ==========================
        ensure_columns(conn, "dados_global", {
            "tel_iso2":           "ALTER TABLE dados_global ADD COLUMN tel_iso2 CHAR(2) NULL AFTER telefone_e164",
            "tel_ddi":            "ALTER TABLE dados_global ADD COLUMN tel_ddi VARCHAR(8) NULL AFTER tel_iso2",
            "country_name":       "ALTER TABLE dados_global ADD COLUMN country_name VARCHAR(191) NULL",
            "processo_fases":     "ALTER TABLE dados_global ADD COLUMN processo_fases JSON NULL",
        
            # NOVAS COLUNAS ADICIONADAS NO SQL (copie e cole exatamente assim):
            "codigo_consulta":          "ALTER TABLE dados_global ADD COLUMN codigo_consulta VARCHAR(50) NULL AFTER id",
            "sexo":                     "ALTER TABLE dados_global ADD COLUMN sexo ENUM('Masculino', 'Feminino', 'Outro', 'Prefiro não informar') NULL AFTER data_nascimento",
            "data_inicio":              "ALTER TABLE dados_global ADD COLUMN data_inicio DATE NULL AFTER nome_curso",
            "data_colecao_grau":        "ALTER TABLE dados_global ADD COLUMN data_colecao_grau DATE NULL AFTER data_inicio",
            "data_expedicao":           "ALTER TABLE dados_global ADD COLUMN data_expedicao DATE NULL AFTER data_colecao_grau",
            "reconhecimento_mec_curso": "ALTER TABLE dados_global ADD COLUMN reconhecimento_mec_curso VARCHAR(255) NULL",
            "status_diploma":           "ALTER TABLE dados_global ADD COLUMN status_diploma ENUM('Ativo', 'Inativo', 'Congelado') DEFAULT 'Inativo' NULL",

            # Documentos anexados pelo admin (aba Documentos / painel_registro.html)
            "arquivo_diploma":          "ALTER TABLE dados_global ADD COLUMN arquivo_diploma VARCHAR(255) NULL",
            "arquivo_historico":        "ALTER TABLE dados_global ADD COLUMN arquivo_historico VARCHAR(255) NULL",
            "arquivo_declaracao":       "ALTER TABLE dados_global ADD COLUMN arquivo_declaracao VARCHAR(255) NULL",
            "arquivo_xml":              "ALTER TABLE dados_global ADD COLUMN arquivo_xml VARCHAR(255) NULL"
        })

        # ==========================
        # TABELAS POR PAÍS
        # ==========================
        exec_many(conn, [

            # BR
            """
            CREATE TABLE IF NOT EXISTS doc_br (
              id CHAR(36) PRIMARY KEY,
              dados_id CHAR(36) NOT NULL,
              cpf CHAR(11) NULL,
              rg VARCHAR(32) NULL,
              rg_orgao VARCHAR(32) NULL,
              rg_uf CHAR(2) NULL,
              UNIQUE KEY uk_doc_br_dados (dados_id),
              INDEX idx_doc_br_cpf (cpf),
              CONSTRAINT fk_doc_br_dados FOREIGN KEY (dados_id)
                REFERENCES dados_global(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,

            # PT
            """
            CREATE TABLE IF NOT EXISTS doc_pt (
              id CHAR(36) PRIMARY KEY,
              dados_id CHAR(36) NOT NULL,
              nif CHAR(9) NULL,
              cc_num VARCHAR(16) NULL,
              cc_emissor VARCHAR(64) NULL,
              UNIQUE KEY uk_doc_pt_dados (dados_id),
              INDEX idx_doc_pt_nif (nif),
              CONSTRAINT fk_doc_pt_dados FOREIGN KEY (dados_id)
                REFERENCES dados_global(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,

            # ES
            """
            CREATE TABLE IF NOT EXISTS doc_es (
              id CHAR(36) PRIMARY KEY,
              dados_id CHAR(36) NOT NULL,
              dni VARCHAR(16) NULL,
              nie VARCHAR(16) NULL,
              UNIQUE KEY uk_doc_es_dados (dados_id),
              INDEX idx_doc_es_dni (dni),
              INDEX idx_doc_es_nie (nie),
              CONSTRAINT fk_doc_es_dados FOREIGN KEY (dados_id)
                REFERENCES dados_global(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,

            # IT
            """
            CREATE TABLE IF NOT EXISTS doc_it (
              id CHAR(36) PRIMARY KEY,
              dados_id CHAR(36) NOT NULL,
              codice_fiscale CHAR(16) NULL,
              UNIQUE KEY uk_doc_it_dados (dados_id),
              INDEX idx_doc_it_cf (codice_fiscale),
              CONSTRAINT fk_doc_it_dados FOREIGN KEY (dados_id)
                REFERENCES dados_global(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,

            # US
            """
            CREATE TABLE IF NOT EXISTS doc_us (
              id CHAR(36) PRIMARY KEY,
              dados_id CHAR(36) NOT NULL,
              ssn CHAR(9) NULL,
              driver_license VARCHAR(32) NULL,
              dl_state CHAR(2) NULL,
              UNIQUE KEY uk_doc_us_dados (dados_id),
              INDEX idx_doc_us_ssn (ssn),
              CONSTRAINT fk_doc_us_dados FOREIGN KEY (dados_id)
                REFERENCES dados_global(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,

            # PE
            """
            CREATE TABLE IF NOT EXISTS doc_pe (
              id CHAR(36) PRIMARY KEY,
              dados_id CHAR(36) NOT NULL,
              dni CHAR(8) NULL,
              UNIQUE KEY uk_doc_pe_dados (dados_id),
              INDEX idx_doc_pe_dni (dni),
              CONSTRAINT fk_doc_pe_dados FOREIGN KEY (dados_id)
                REFERENCES dados_global(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,

            # EC
            """
            CREATE TABLE IF NOT EXISTS doc_ec (
              id CHAR(36) PRIMARY KEY,
              dados_id CHAR(36) NOT NULL,
              cedula CHAR(10) NULL,
              UNIQUE KEY uk_doc_ec_dados (dados_id),
              INDEX idx_doc_ec_cedula (cedula),
              CONSTRAINT fk_doc_ec_dados FOREIGN KEY (dados_id)
                REFERENCES dados_global(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,

            # CO
            """
            CREATE TABLE IF NOT EXISTS doc_co (
              id CHAR(36) PRIMARY KEY,
              dados_id CHAR(36) NOT NULL,
              cc VARCHAR(12) NULL,
              UNIQUE KEY uk_doc_co_dados (dados_id),
              INDEX idx_doc_co_cc (cc),
              CONSTRAINT fk_doc_co_dados FOREIGN KEY (dados_id)
                REFERENCES dados_global(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,
        ])

        # =============================
        # NOVA TABELA processo_fases
        # =============================
        exec_many(conn, [
            """
            CREATE TABLE IF NOT EXISTS processo_fases (
              id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
              ordem TINYINT NOT NULL,
              peso TINYINT NOT NULL,
              rotulo VARCHAR(191) NOT NULL,
              slug VARCHAR(191) NOT NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,

            # RastreiOS (mantido)
            """
            CREATE TABLE IF NOT EXISTS rastreios (
              id CHAR(36) PRIMARY KEY,
              dados_id CHAR(36) NOT NULL,
              codigo VARCHAR(191) NOT NULL,
              descricao TEXT NULL,
              criado_em DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
              INDEX idx_rastreio_dados (dados_id),
              CONSTRAINT fk_rast_dados FOREIGN KEY (dados_id)
                REFERENCES dados_global(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
        ])

        conn.commit()

    finally:
        conn.close()


# Inicializa schema
ensure_tables()

# ===============================
# Regras de documentos por país
# ===============================
DOC_RULES = {
    "BR": {
        "fields": ["cpf", "rg", "rg_orgao", "rg_uf"],
        "regex": {
            "cpf": re.compile(r"^\d{11}$"),
            "rg": re.compile(r"^[0-9A-Za-z.\-]{3,32}$"),
            "rg_orgao": re.compile(r"^[A-Z0-9]{2,10}$"),
            "rg_uf": re.compile(r"^[A-Z]{2}$"),
        },
        "normalize": {
            "cpf": lambda s: re.sub(r"\D", "", s or "")[:11],
            "rg":  lambda s: re.sub(r"\s+", "", (s or "").upper())[:32],
            "rg_orgao": lambda s: (s or "").upper()[:10],
            "rg_uf": lambda s: (s or "").upper()[:2],
        },
        "table": "doc_br",
        "canonical": ("cpf", "CPF"),
    },
    "PT": {
        "fields": ["nif", "cc_num", "cc_emissor"],
        "regex": {
            "nif": re.compile(r"^\d{9}$"),
            "cc_num": re.compile(r"^[A-Z0-9]{4,16}$"),
        },
        "normalize": {
            "nif": lambda s: re.sub(r"\D", "", s or "")[:9],
            "cc_num": lambda s: re.sub(r"\s+", "", (s or "").upper())[:16],
            "cc_emissor": lambda s: (s or "").strip()[:64],
        },
        "table": "doc_pt",
        "canonical": ("nif", "NIF"),
    },
    "ES": {
        "fields": ["dni", "nie"],
        "regex": {
            "dni": re.compile(r"^[0-9]{8}[A-Z]$"),
            "nie": re.compile(r"^[XYZ][0-9]{7}[A-Z]$"),
        },
        "normalize": {
            "dni": lambda s: (s or "").upper().replace(" ", ""),
            "nie": lambda s: (s or "").upper().replace(" ", ""),
        },
        "table": "doc_es",
        "canonical": ("dni", "DNI"),
    },
    "IT": {
        "fields": ["codice_fiscale"],
        "regex": {"codice_fiscale": re.compile(r"^[A-Z0-9]{16}$")},
        "normalize": {"codice_fiscale": lambda s: (s or "").upper().strip()[:16]},
        "table": "doc_it",
        "canonical": ("codice_fiscale", "Codice Fiscale"),
    },
    "US": {
        "fields": ["ssn", "driver_license", "dl_state"],
        "regex": {
            "ssn": re.compile(r"^\d{9}$"),
            "driver_license": re.compile(r"^[A-Z0-9\-]{4,32}$"),
            "dl_state": re.compile(r"^[A-Z]{2}$"),
        },
        "normalize": {
            "ssn": lambda s: re.sub(r"\D", "", s or "")[:9],
            "driver_license": lambda s: re.sub(r"\s+", "", (s or "").upper())[:32],
            "dl_state": lambda s: (s or "").upper()[:2],
        },
        "table": "doc_us",
        "canonical": ("ssn", "SSN"),
    },
    "PE": {
        "fields": ["dni"],
        "regex": {"dni": re.compile(r"^\d{8}$")},
        "normalize": {"dni": lambda s: re.sub(r"\D", "", s or "")[:8]},
        "table": "doc_pe",
        "canonical": ("dni", "DNI"),
    },
    "EC": {
        "fields": ["cedula"],
        "regex": {"cedula": re.compile(r"^\d{10}$")},
        "normalize": {"cedula": lambda s: re.sub(r"\D", "", s or "")[:10]},
        "table": "doc_ec",
        "canonical": ("cedula", "CÉDULA"),
    },
    "CO": {
        "fields": ["cc"],
        "regex": {"cc": re.compile(r"^\d{6,10}$")},
        "normalize": {"cc": lambda s: re.sub(r"\D", "", s or "")[:10]},
        "table": "doc_co",
        "canonical": ("cc", "CC"),
    },
}

def upsert_country_document(conn, pais: str, dados_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    pais = (pais or "").upper()
    rules = DOC_RULES.get(pais)
    if not rules:
        return {"tipo": None, "valor": None}

    table  = rules["table"]
    fields = rules["fields"]
    regex  = rules["regex"]
    norm   = rules["normalize"]

    # ---- (1) Aliases aceitos vindos do front (documento_*) ----
    ALIASES = {
        "BR": {"documento_cpf": "cpf", "documento_rg": "rg", "rg_orgao": "rg_orgao", "rg_uf": "rg_uf"},
        "PT": {"documento_nif": "nif", "documento_cc": "cc_num", "cc_emissor": "cc_emissor"},
        "ES": {"documento_dni": "dni", "documento_nie": "nie"},
        "IT": {"documento_cf": "codice_fiscale"},
        "US": {"documento_ssn": "ssn", "documento_dl": "driver_license", "dl_state": "dl_state"},
        "PE": {"documento_dni": "dni"},
        "EC": {"documento_cedula": "cedula"},
        "CO": {"documento_cedula": "cc"},
    }

    # ---- (2) Se veio documento_valor + documento_tipo, mapear para o campo certo ----
    # tipo do select no front pode vir "CPF", "RG", "NIF", "CC", "SSN", etc.
    tipo = (payload.get("documento_tipo") or "").strip().upper()
    valor_principal = payload.get("documento_valor")

    # mapeia o tipo para o nome de coluna por país
    TIPO2FIELD = {
        "BR": {"CPF": "cpf", "RG": "rg"},
        "PT": {"NIF": "nif", "CC": "cc_num"},
        "ES": {"DNI": "dni", "NIE": "nie"},
        "IT": {"CODICE FISCALE": "codice_fiscale", "CF": "codice_fiscale"},
        "US": {"SSN": "ssn", "DL": "driver_license"},
        "PE": {"DNI": "dni"},
        "EC": {"CÉDULA": "cedula", "CEDULA": "cedula"},
        "CO": {"CC": "cc"},
    }

    # cria uma cópia normalizada do payload, aceitando aliases
    incoming: Dict[str, Any] = dict(payload)

    # aplica documento_valor -> campo específico
    if valor_principal and tipo:
        field_from_tipo = (TIPO2FIELD.get(pais, {}) or {}).get(tipo)
        if field_from_tipo:
            incoming[field_from_tipo] = valor_principal

    # aplica aliases documento_* -> campo real
    for k, v in list(incoming.items()):
        alias_map = ALIASES.get(pais, {})
        real = alias_map.get(k)
        if real:
            incoming[real] = v

    # ---- (3) Normaliza e valida apenas os fields aceitos desse país ----
    values: Dict[str, Any] = {}
    for f in fields:
        raw = incoming.get(f)
        if raw is None or raw == "":
            continue
        v = norm.get(f, lambda s: s)(raw)
        if f in regex and v and not regex[f].match(v):
            raise ValueError(f"campo {f} inválido para {pais}")
        values[f] = v

    if not values:
        # nada válido para gravar
        return {"tipo": None, "valor": None}

    # ---- (4) UPSERT: salva TUDO que chegou (CPF e RG; NIF e CC; etc.) ----
    cols = ["id", "dados_id"] + list(values.keys())
    ph   = ["%s"] * len(cols)
    vals = [new_uuid(), dados_id] + list(values.values())
    sets = ", ".join([f"{k}=VALUES({k})" for k in ["dados_id"] + list(values.keys())])

    sql = f"""
      INSERT INTO {table} ({", ".join(cols)}) VALUES ({", ".join(ph)})
      ON DUPLICATE KEY UPDATE {sets}
    """
    with conn.cursor() as cur:
        cur.execute(sql, tuple(vals))

    # ---- (5) Define canônico (o que sobe para dados_global) ----
    canon_field, canon_type = rules["canonical"]  # ex.: ("cpf", "CPF")
    canon_value = values.get(canon_field)

    # ES: se não veio DNI mas veio NIE, usar NIE como canônico
    if pais == "ES" and not canon_value and values.get("nie"):
        canon_field, canon_type = "nie", "NIE"
        canon_value = values["nie"]

    # Se usuário escolheu explicitamente o tipo, respeitar (se existir o campo correspondente)
    if valor_principal and tipo:
        chosen_field = (TIPO2FIELD.get(pais, {}) or {}).get(tipo)
        if chosen_field and values.get(chosen_field):
            canon_field = chosen_field
            canon_type  = tipo
            canon_value = values[chosen_field]

    return {"tipo": canon_type, "valor": canon_value}

# ===============================
# Rotas
# ===============================
@app.get("/health")
def health():
    return jsonify(ok=True, time=now_utc().isoformat() + "Z")

@app.post("/save_draft")
def save_draft():
    require_owner_or_admin()   # ⬅️ ADICIONA AQUI
    require_json()
    payload = request.get_json(silent=True) or {}

    email         = normalize_email(payload.get("email", ""))
    telefone_raw  = payload.get("telefone", "") or payload.get("telefone_e164", "")
    pais          = (payload.get("pais") or "").upper()[:2]
    country_name  = payload.get("country_name")

    if not email or not telefone_raw or not pais:
        return jsonify(ok=False, error="faltam campos: email, telefone, pais"), 400

    telefone_e164 = normalize_phone(telefone_raw, pais)
    origem_form   = payload.get("origem_form")
    utm = {
        "utm_source":   payload.get("utm_source"),
        "utm_medium":   payload.get("utm_medium"),
        "utm_campaign": payload.get("utm_campaign"),
        "utm_term":     payload.get("utm_term"),
        "utm_content":  payload.get("utm_content"),
    }
    gclid = payload.get("gclid") or request.args.get("gclid") or request.cookies.get("gclid")

    ua      = request.headers.get("User-Agent", "")
    ua_info = parse_user_agent(ua)

    client_ip = get_client_ip()
    ip_bin    = inet_to_bin(client_ip)

    tel_iso2 = (payload.get("tel_iso2") or "").upper()[:2] or None
    tel_ddi  = (payload.get("tel_ddi") or "").strip() or None

    # Aceita forçar um novo registro via JSON ou querystring
    force_new = (
        str(payload.get("force_new")).lower() in ("1","true","t","yes","y")
    ) or (request.args.get("new") == "1")
    
    # Se forçar, sempre gera um UUID novo e ignora payload["id"]
    lead_id = new_uuid() if force_new else (payload.get("id") or new_uuid())

    # Dono/ADM via g.* (preenchido no before_request)
    owner = owner_kwargs() or {}

    conn = db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO dados_global
                (id, pais, country_name, email, telefone_e164, tel_iso2, tel_ddi,
                 gclid, utm_source, utm_medium, utm_campaign, utm_term, utm_content,
                 ua_raw, device_brand, device_model, os_name, os_version, browser_name, browser_version,
                 is_mobile, is_tablet, is_pc, is_bot, origem_form, ip_raw, passo_atual, status,
                 adm_owner_id, adm_owner_nome, adm_owner_slug)
                VALUES
                (%s,%s,%s,%s,%s,%s,%s,
                 %s,%s,%s,%s,%s,%s,
                 %s,%s,%s,%s,%s,%s,%s,
                 %s,%s,%s,%s,%s,%s,%s,%s,
                 %s,%s,%s)
                ON DUPLICATE KEY UPDATE
                  pais=VALUES(pais),
                  country_name=VALUES(country_name),
                  email=VALUES(email),
                  telefone_e164=VALUES(telefone_e164),
                  tel_iso2=VALUES(tel_iso2),
                  tel_ddi=VALUES(tel_ddi),
                  gclid=VALUES(gclid),
                  utm_source=VALUES(utm_source),
                  utm_medium=VALUES(utm_medium),
                  utm_campaign=VALUES(utm_campaign),
                  utm_term=VALUES(utm_term),
                  utm_content=VALUES(utm_content),
                  ua_raw=VALUES(ua_raw),
                  device_brand=VALUES(device_brand),
                  device_model=VALUES(device_model),
                  os_name=VALUES(os_name),
                  os_version=VALUES(os_version),
                  browser_name=VALUES(browser_name),
                  browser_version=VALUES(browser_version),
                  is_mobile=VALUES(is_mobile),
                  is_tablet=VALUES(is_tablet),
                  is_pc=VALUES(is_pc),
                  is_bot=VALUES(is_bot),
                  origem_form=VALUES(origem_form),
                  ip_raw=VALUES(ip_raw),
                  passo_atual=GREATEST(passo_atual, VALUES(passo_atual)),
                  atualizado_em=CURRENT_TIMESTAMP(6),
                  adm_owner_id   = COALESCE(adm_owner_id,   VALUES(adm_owner_id)),
                  adm_owner_nome = COALESCE(adm_owner_nome, VALUES(adm_owner_nome)),
                  adm_owner_slug = COALESCE(adm_owner_slug, VALUES(adm_owner_slug))
            """, (
                lead_id, pais, country_name, email, telefone_e164, tel_iso2, tel_ddi,
                gclid, utm["utm_source"], utm["utm_medium"], utm["utm_campaign"], utm["utm_term"], utm["utm_content"],
                clamp_str(ua_info.get("ua_raw"), 2000),
                clamp_str(ua_info.get("device_brand"), 191),
                clamp_str(ua_info.get("device_model"), 191),
                clamp_str(ua_info.get("os_name"), 64),
                clamp_str(ua_info.get("os_version"), 64),
                clamp_str(ua_info.get("browser_name"), 64),
                clamp_str(ua_info.get("browser_version"), 64),
                int(bool(ua_info.get("is_mobile"))),
                int(bool(ua_info.get("is_tablet"))),
                int(bool(ua_info.get("is_pc"))),
                int(bool(ua_info.get("is_bot"))),
                clamp_str(origem_form, 191),
                ip_bin,
                int(payload.get("passo_atual") or 1),
                "rascunho",
                owner.get("adm_owner_id"), owner.get("adm_owner_nome"), owner.get("adm_owner_slug")
            ))
        conn.commit()
    finally:
        conn.close()

    return jsonify(ok=True, id=lead_id)

@app.post("/step/<int:n>")
def step(n: int):
    require_owner_or_admin()   # ⬅️
    require_json()
    payload = request.get_json(silent=True) or {}
    lead_id = payload.get("id")
    if not lead_id:
        return jsonify(ok=False, error="id ausente"), 400

    allowed_cols = {
        "nome_completo", "data_nascimento", "cidade_nascimento",
        "documento_tipo", "documento_valor", "orgao_emissor",
        "nome_pai", "nome_mae", "nome_curso",
        "data_fim_curso_superior", "cidade_fim_curso",
        "instituto_secundaria", "data_fim_secundaria",
        "origem_form"
    }

    conn = db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT pais FROM dados_global WHERE id=%s", (lead_id,))
            row = cur.fetchone()
            if not row:
                return jsonify(ok=False, error="lead não encontrado"), 404
            pais = (row["pais"] or "").upper()

        doc_tipo, doc_valor = None, None
        if n == 1 and pais in DOC_RULES:
            try:
                res = upsert_country_document(conn, pais, lead_id, payload)
                doc_tipo, doc_valor = res["tipo"], res["valor"]
            except ValueError as ve:
                return jsonify(ok=False, error=str(ve)), 400

        sets, vals = [], []
        for k, v in payload.items():
            if k in allowed_cols:
                sets.append(f"{k}=%s")
                vals.append(v)

        if doc_valor:
            sets.append("documento_tipo=%s");   vals.append(doc_tipo)
            sets.append("documento_valor=%s"); vals.append(re.sub(r"[.\-\s]", "", str(doc_valor)).upper())

        sets.append("passo_atual=%s"); vals.append(n)

        owner = owner_kwargs() or {}
        sets.extend([
            "adm_owner_id   = COALESCE(adm_owner_id, %s)",
            "adm_owner_nome = COALESCE(adm_owner_nome, %s)",
            "adm_owner_slug = COALESCE(adm_owner_slug, %s)",
        ])
        vals.extend([owner.get("adm_owner_id"), owner.get("adm_owner_nome"), owner.get("adm_owner_slug")])

        sql = f"UPDATE dados_global SET {', '.join(sets)} WHERE id=%s"
        vals.append(lead_id)

        with conn.cursor() as cur:
            cur.execute(sql, tuple(vals))
        conn.commit()

        return jsonify(ok=True, id=lead_id, passo_atual=n)
    finally:
        conn.close()

@app.post("/upload")
def upload():
    require_owner_or_admin()   # ⬅️
    lead_id = request.form.get("id")
    tipo = request.form.get("tipo")
    f = request.files.get("file")
    if not lead_id or not tipo or not f:
        return jsonify(ok=False, error="id, tipo e file são obrigatórios"), 400

    f.stream.seek(0, io.SEEK_END)
    size = f.stream.tell()
    f.stream.seek(0)
    if size > MAX_UPLOAD_BYTES:
        return jsonify(ok=False, error="arquivo grande demais"), 400

    mime = f.mimetype or "application/octet-stream"
    if mime not in ALLOWED_MIME:
        return jsonify(ok=False, error=f"mime não permitido: {mime}"), 415

    filename = secure_filename(f.filename or f"{tipo}.bin")
    lead_dir = os.path.join(UPLOAD_DIR, lead_id)
    os.makedirs(lead_dir, exist_ok=True)
    dest_path = os.path.join(lead_dir, filename)
    f.save(dest_path)

    h = hashlib.sha256()
    with open(dest_path, "rb") as fp:
        for chunk in iter(lambda: fp.read(8192), b""):
            h.update(chunk)
    sha_hex = h.hexdigest()

    conn = db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO dados_uploads (id, dados_id, tipo, caminho, mime, sha256_hex, tamanho_bytes)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
            """, (new_uuid(), lead_id, tipo, dest_path, mime, sha_hex, size))
        conn.commit()
    finally:
        conn.close()

    return jsonify(ok=True, id=lead_id, tipo=tipo, path=dest_path, sha256=sha_hex, size=size)

@app.post("/submit")
def submit():
    require_owner_or_admin()   # ⬅️
    require_json()
    payload = request.get_json(silent=True) or {}
    lead_id = payload.get("id")
    consent = bool(payload.get("consentimento", True))
    if not lead_id:
        return jsonify(ok=False, error="id ausente"), 400

    conn = db_conn()
    row = None
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM dados_global WHERE id=%s", (lead_id,))
            row = cur.fetchone()
    finally:
        conn.close()

    if not row:
        return jsonify(ok=False, error="lead não encontrado"), 404

    missing = []
    for field in ("email", "telefone_e164", "pais", "nome_completo"):
        if not (row.get(field) or payload.get(field)):
            missing.append(field)
    if missing:
        return jsonify(ok=False, error=f"faltam campos: {', '.join(missing)}"), 400

    email = normalize_email(payload.get("email") or row["email"])
    telefone_e164 = normalize_phone(payload.get("telefone") or row["telefone_e164"], row["pais"])

    email_hash = hash_email_for_google(email)
    phone_hash = hash_phone_for_google(telefone_e164)

    documento_tipo = payload.get("documento_tipo") or row.get("documento_tipo")
    documento_valor = payload.get("documento_valor") or row.get("documento_valor")

    pais_submit = (row.get("pais") or "").upper()
    rules = DOC_RULES.get(pais_submit)
    if rules:
        table = rules["table"]
        conn = db_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM {table} WHERE dados_id=%s", (lead_id,))
                d = cur.fetchone() or {}
                canon_field, canon_label = rules["canonical"]
                v = d.get(canon_field)
                if pais_submit == "ES" and not v:
                    v = d.get("nie")
                    if v: canon_label = "NIE"
                if v:
                    documento_tipo = canon_label
                    documento_valor = v
        finally:
            conn.close()

    if documento_valor:
        documento_valor = re.sub(r"[.\-\s]", "", str(documento_valor)).upper()

    client_ip = get_client_ip()
    geo = geoip_lookup(client_ip)
    ua = request.headers.get("User-Agent", "")
    ua_info = parse_user_agent(ua)

    conn = db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE dados_global
                SET
                  email=%s,
                  telefone_e164=%s,
                  documento_tipo=%s,
                  documento_valor=%s,
                  consentimento=%s,
                  consent_timestamp=CURRENT_TIMESTAMP(6),
                  status=%s,
                  passo_atual=%s,
                  hash_email_sha256=%s,
                  hash_phone_sha256=%s,

                  ip_raw=%s,
                  ip_detected_country=%s,
                  ip_country_name=%s,
                  ip_city=%s,
                  ip_region=%s,
                  ip_lat=%s,
                  ip_lon=%s,
                  ip_timezone=%s,
                  ip_isp=%s,
                  ip_organization=%s,

                  ua_raw=%s,
                  device_brand=%s,
                  device_model=%s,
                  os_name=%s,
                  os_version=%s,
                  browser_name=%s,
                  browser_version=%s,
                  is_mobile=%s,
                  is_tablet=%s,
                  is_pc=%s,
                  is_bot=%s
                WHERE id=%s
            """, (
                email, telefone_e164, documento_tipo, documento_valor,
                int(consent), "completo", max(int(row.get("passo_atual") or 0), 99),
                email_hash, phone_hash,

                inet_to_bin(geo.get("ip_raw") or client_ip),
                clamp_str(geo.get("ip_detected_country"), 2),
                clamp_str(geo.get("ip_country_name"), 191),
                clamp_str(geo.get("ip_city"), 191),
                clamp_str(geo.get("ip_region"), 191),
                geo.get("ip_lat"), geo.get("ip_lon"),
                clamp_str(geo.get("ip_timezone"), 64),
                clamp_str(geo.get("ip_isp"), 191),
                clamp_str(geo.get("ip_organization"), 191),

                clamp_str(ua_info.get("ua_raw"), 2000),
                clamp_str(ua_info.get("device_brand"), 191),
                clamp_str(ua_info.get("device_model"), 191),
                clamp_str(ua_info.get("os_name"), 64),
                clamp_str(ua_info.get("os_version"), 64),
                clamp_str(ua_info.get("browser_name"), 64),
                clamp_str(ua_info.get("browser_version"), 64),
                int(bool(ua_info.get("is_mobile"))),
                int(bool(ua_info.get("is_tablet"))),
                int(bool(ua_info.get("is_pc"))),
                int(bool(ua_info.get("is_bot"))),

                lead_id
            ))
        conn.commit()
    finally:
        conn.close()

    return jsonify(ok=True, id=lead_id, status="completo", geo_captured=True, device_captured=True)

@app.post("/submit_address")
def submit_address():
    require_owner_or_admin()   # ⬅️
    require_json()
    payload = request.get_json(silent=True) or {}
    lead_id = payload.get("id")
    if not lead_id:
        return jsonify(ok=False, error="id ausente"), 400

    if payload.get("addr1") and not payload.get("address_line1"):
        payload["address_line1"] = payload["addr1"]
    if payload.get("addr2") and not payload.get("address_line2"):
        payload["address_line2"] = payload["addr2"]
    if payload.get("postal") and not payload.get("postal_code"):
        payload["postal_code"] = payload["postal"]
    if payload.get("stateRegion") and not payload.get("state_region"):
        payload["state_region"] = payload["stateRegion"]
    if payload.get("addr_number") and not payload.get("address_number"):
        payload["address_number"] = payload["addr_number"]

    addr = {
        "pais": (payload.get("pais") or "").upper()[:2],
        "address_line1": payload.get("address_line1"),
        "address_number": payload.get("address_number"),
        "address_line2": payload.get("address_line2"),
        "postal_code": payload.get("postal_code"),
        "city": payload.get("city"),
        "state_region": payload.get("state_region"),
        "province_code": payload.get("province_code"),
        "latitude": payload.get("latitude"),
        "longitude": payload.get("longitude"),
    }

    for k in ("pais", "address_line1", "postal_code", "city", "state_region"):
        if not addr.get(k):
            return jsonify(ok=False, error=f"endereco: campo {k} obrigatório"), 400

    if addr["pais"] == "BR":
        cep = re.sub(r"\D", "", addr["postal_code"] or "")
        if not re.match(r"^\d{8}$", cep):
            return jsonify(ok=False, error="CEP inválido (BR)"), 400
        addr["postal_code"] = cep
    if addr["pais"] == "ES":
        if not re.match(r"^\d{5}$", str(addr["postal_code"])):
            return jsonify(ok=False, error="Código postal inválido (ES)"), 400
    if addr["pais"] == "PT":
        pc = str(addr["postal_code"])
        if not re.match(r"^\d{4}-\d{3}$", pc):
            if re.match(r"^\d{7}$", pc):
                addr["postal_code"] = f"{pc[:4]}-{pc[4:]}"
            else:
                return jsonify(ok=False, error="Código postal inválido (PT)"), 400

    conn = db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO dados_enderecos
                (id, dados_id, pais, address_line1, address_number, address_line2,
                 postal_code, city, state_region, province_code, latitude, longitude)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                new_uuid(), lead_id, addr["pais"], addr["address_line1"], addr.get("address_number"),
                addr.get("address_line2"), addr["postal_code"], addr["city"], addr["state_region"],
                addr.get("province_code"), addr.get("latitude"), addr.get("longitude")
            ))
            cur.execute("UPDATE dados_global SET status=%s WHERE id=%s", ("enviado", lead_id))
        conn.commit()
    finally:
        conn.close()

    return jsonify(ok=True, id=lead_id, status="enviado")

@app.get("/resume/<lead_id>")
def resume(lead_id):
    conn = db_conn()
    try:
        data = {}
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM dados_global WHERE id=%s", (lead_id,))
            data["lead"] = cur.fetchone()
            if not data["lead"]:
                return jsonify(ok=False, error="lead não encontrado"), 404
            cur.execute("""
                SELECT id, tipo, caminho, mime, tamanho_bytes, criado_em
                  FROM dados_uploads WHERE dados_id=%s
            """, (lead_id,))
            data["uploads"] = cur.fetchall()
            cur.execute("""
                SELECT * FROM dados_enderecos
                 WHERE dados_id=%s ORDER BY criado_em DESC LIMIT 1
            """, (lead_id,))
            data["endereco"] = cur.fetchone()

        ip_raw = data["lead"].get("ip_raw")
        if ip_raw:
            try:
                if len(ip_raw) == 4:
                    data["lead"]["ip_raw_str"] = socket.inet_ntop(socket.AF_INET, ip_raw)
                elif len(ip_raw) == 16:
                    data["lead"]["ip_raw_str"] = socket.inet_ntop(socket.AF_INET6, ip_raw)
            except Exception:
                pass
        return jsonify(ok=True, data=data)
    finally:
        conn.close()

# UI
@app.get("/registration")
def index():
    # só mostra o formulário se ADM estiver logado OU houver owner vindo do link assinado
    if not (session_is_adm() or getattr(g, "adm_owner_id", None)):
        return render_template("no_owner.html",
                               msg="Não foi possível identificar o administrador. Acesse pelo link compartilhado pelo ADM."), 403
    return render_template("index.html")

@app.get("/painel/ui")
def painel_ui():
    # só repassa (o JS já lê ?email=... da própria URL)
    return render_template("painel.html")

# =============================== Dectect IP e GeoIP ===============================
@app.post("/detect_ip")
def detect_ip():
    ip = get_client_ip()
    geo = geoip_lookup(ip) if ip else {}
    return jsonify({
        "status": "success" if geo else "fail",
        "query": ip,
        "country": geo.get("ip_country_name"),
        "countryCode": (geo.get("ip_detected_country") or "").upper() or None
    })

@app.get("/draft/<lead_id>")
def get_draft(lead_id):
    conn = db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM dados_global WHERE id=%s", (lead_id,))
            row = cur.fetchone()
            if not row:
                return jsonify({"ok": False, "error": "not_found"}), 404

            pais = (row.get("pais") or "").upper()
            doc_extra = {}
            rules = DOC_RULES.get(pais)
            if rules:
                table = rules["table"]
                cur.execute(f"SELECT * FROM {table} WHERE dados_id=%s", (lead_id,))
                drow = cur.fetchone() or {}
                for k in ("id", "dados_id"):
                    if k in drow:
                        del drow[k]
                doc_extra = drow

        payload = {
            "pais": row["pais"],
            "country_name": row.get("country_name"),
            "email": row["email"],
            "telefone_e164": row.get("telefone_e164"),
            "tel_iso2": row.get("tel_iso2"),
            "tel_ddi": row.get("tel_ddi"),
            "nome_completo": row.get("nome_completo"),
            "data_nascimento": row.get("data_nascimento"),
            "cidade_nascimento": row.get("cidade_nascimento"),
            "documento_tipo": row.get("documento_tipo"),
            "documento_valor": row.get("documento_valor"),
            "orgao_emissor": row.get("orgao_emissor"),
            "nome_pai": row.get("nome_pai"),
            "nome_mae": row.get("nome_mae"),
            "nome_curso": row.get("nome_curso"),
            "data_fim_curso_superior": row.get("data_fim_curso_superior"),
            "cidade_fim_curso": row.get("cidade_fim_curso"),
            "instituto_secundaria": row.get("instituto_secundaria"),
            "data_fim_secundaria": row.get("data_fim_secundaria"),
            **doc_extra,
        }
        return jsonify(payload)
    finally:
        conn.close()

# =============================== Admin view de uploads ===============================
@app.get("/admin/upload/<upload_id>")
def admin_view_upload(upload_id):
    require_owner_or_admin()

    conn = db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT caminho, mime
                FROM dados_uploads
                WHERE id=%s
                LIMIT 1
            """, (upload_id,))
            row = cur.fetchone()
            if not row:
                abort(404)

            path = row["caminho"]
            mime = row["mime"]

        if not os.path.exists(path):
            abort(404)

        return send_file(path, mimetype=mime)

    finally:
        conn.close()

 
# ===============================
# Main
# ===============================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=9595, debug=True)

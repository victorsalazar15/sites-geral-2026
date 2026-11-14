import os
import sqlite3
import sys
import secrets
import time
from datetime import datetime, timezone
from functools import wraps

import requests
from flask import Flask, render_template, request, redirect, url_for, session, abort
from werkzeug.security import generate_password_hash, check_password_hash

from courses import COURSES, CURSOS_DESTAQUE

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "logs.db")
SECRET_KEY_PATH = os.path.join(BASE_DIR, "flask_secret.key")

ADMIN_PASSWORD_HASH = generate_password_hash("Scorpion@318")

MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300
LOGIN_LOCKOUT_SECONDS = 900
MAX_PASSWORD_LENGTH = 200

IPQUALITYSCORE_KEY = "9PBU3RZDmlWBG2aDLAFI1WpqKyNWSIC0"
BROWSER_UA_HINTS = ("mozilla", "chrome", "safari", "firefox", "edg/", "opera")

MODES = ("off", "auto", "block", "force_human")

BOT_SIGNATURES = [
    ("google", [
        "googlebot", "adsbot-google", "mediapartners-google", "google-ads",
        "google-ads-creatives-assistant", "google-ads-creatives",
        "google-ads-conversions", "googleads",
        "apis-google", "googleweblight", "feedfetcher-google",
        "google-read-aloud", "duplexweb-google", "google-inspectiontool",
        "google-structured-data-testing-tool", "google-page-speed",
        "google-safety", "google-xrawler", "googleother",
        "storebot-google",
    ]),
    ("bing", ["bingbot", "bingpreview", "adidxbot", "msnbot"]),
    ("facebook", ["facebookexternalhit", "facebot", "fbav", "fban", "fb_iab", "meta-externalagent", "facebookcatalog"]),
    ("cloudflare", ["cloudflarebot", "cloudflare-traffic-manager", "cloudflare healthchecks", "cf-network"]),
    ("yahoo", ["slurp"]),
    ("duckduckgo", ["duckduckbot"]),
    ("baidu", ["baiduspider"]),
    ("yandex", ["yandexbot"]),
    ("linkedin", ["linkedinbot"]),
    ("crawler_generico", [
        "ia_archiver", "semrush", "mj12bot", "ahrefsbot", "dotbot",
        "petalbot", "sogou", "qwantbot",
    ]),
    ("script_cliente", [
        "curl", "wget", "python-requests", "httpclient", "libwww-perl",
        "java/", "okhttp", "go-http-client", "powershell", "http.rb",
        "axios", "node-fetch", "aiohttp", "java-http",
    ]),
]


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            ip TEXT NOT NULL,
            user_agent TEXT,
            classification TEXT NOT NULL,
            bot_name TEXT,
            served_page TEXT NOT NULL,
            mode_at_request TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS login_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip TEXT NOT NULL,
            ts REAL NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def get_mode():
    """Le o modo de operacao; em qualquer falha devolve "auto".

    Esta funcao roda no caminho publico. Banco travado, corrompido ou disco
    cheio nao devem impedir o site de servir uma pagina.
    """
    conn = None
    row = None
    try:
        conn = sqlite3.connect(DB_PATH, timeout=5)
        row = conn.execute("SELECT value FROM settings WHERE key = 'mode'").fetchone()
    except Exception as exc:
        sys.stderr.write("get_mode falhou, usando 'auto': %s\n" % exc)
        sys.stderr.flush()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    if row and row[0] in MODES:
        return row[0]
    return "auto"


def set_mode(mode):
    if mode not in MODES:
        return
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO settings (key, value) VALUES ('mode', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (mode,),
    )
    conn.commit()
    conn.close()


def classify_by_ua(user_agent):
    ua_low = (user_agent or "").lower()
    if not ua_low:
        return True, "user_agent_vazio"
    for name, signatures in BOT_SIGNATURES:
        for sig in signatures:
            if sig in ua_low:
                return True, name
    return False, None


def check_ipqs(ip, user_agent):
    """Consulta o IPQualityScore. Retorna (is_vpn_like, ipqs_thinks_bot)."""
    try:
        params = {
            "user_agent": user_agent,
            "strictness": 1,
            "allow_public_access_points": "true",
            "lighter_penalties": "false",
        }
        resp = requests.get(
            f"https://www.ipqualityscore.com/api/json/ip/{IPQUALITYSCORE_KEY}/{ip}",
            params=params,
            timeout=3,
        ).json()
        if not resp.get("success"):
            return False, False
        is_vpn_like = bool(resp.get("vpn") or resp.get("proxy") or resp.get("tor"))
        ipqs_thinks_bot = bool(resp.get("is_crawler") or resp.get("bot_status"))
        return is_vpn_like, ipqs_thinks_bot
    except Exception:
        return False, False


def classify(ip, user_agent):
    """Classifica o visitante: (is_bot, bot_name, is_vpn_like)."""
    is_bot, bot_name = classify_by_ua(user_agent)
    is_vpn_like = False

    if not is_bot:
        is_vpn_like, ipqs_thinks_bot = check_ipqs(ip, user_agent)
        if ipqs_thinks_bot:
            ua_low = (user_agent or "").lower()
            browser_like = any(hint in ua_low for hint in BROWSER_UA_HINTS)
            if not browser_like:
                is_bot = True
                bot_name = "ipqs"

    return is_bot, bot_name, is_vpn_like


def client_ip():
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.remote_addr or "-"


def log_visit(ip, user_agent, classification, bot_name, served_page, mode):
    """Registra a visita sem nunca propagar erro.

    O log e acessorio: nao pode derrubar a pagina. Em 2026-11-10 o disco da VPS
    encheu, o INSERT falhou com "database or disk is full" e o site passou a
    devolver HTTP 500 para todo mundo. A partir daqui a falha vira so uma linha
    no journal.
    """
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH, timeout=5)
        conn.execute(
            "INSERT INTO visits (ts, ip, user_agent, classification, bot_name, served_page, mode_at_request) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ip,
                user_agent,
                classification,
                bot_name,
                served_page,
                mode,
            ),
        )
        conn.commit()
    except Exception as exc:
        sys.stderr.write("log_visit falhou, visita nao registrada: %s\n" % exc)
        sys.stderr.flush()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def load_secret_key():
    if not os.path.exists(SECRET_KEY_PATH):
        with open(SECRET_KEY_PATH, "w") as f:
            f.write(secrets.token_hex(32))
        os.chmod(SECRET_KEY_PATH, 0o600)
    with open(SECRET_KEY_PATH) as f:
        return f.read().strip()


app.secret_key = load_secret_key()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax",
)


def too_many_attempts(ip):
    now = time.time()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM login_attempts WHERE ts < ?", (now - LOGIN_LOCKOUT_SECONDS,))
    row = conn.execute(
        "SELECT COUNT(*) FROM login_attempts WHERE ip = ? AND ts > ?",
        (ip, now - LOGIN_WINDOW_SECONDS),
    ).fetchone()
    conn.commit()
    conn.close()
    return row[0] >= MAX_LOGIN_ATTEMPTS


def record_failed_attempt(ip):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT INTO login_attempts (ip, ts) VALUES (?, ?)", (ip, time.time()))
    conn.commit()
    conn.close()


def clear_attempts(ip):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM login_attempts WHERE ip = ?", (ip,))
    conn.commit()
    conn.close()


def get_csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def check_csrf():
    token = request.form.get("csrf_token", "")
    expected = session.get("csrf_token", "")
    if not expected or not secrets.compare_digest(token, expected):
        abort(403)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("authed"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorated


init_db()


@app.get("/")
def index():
    user_agent = request.headers.get("User-Agent", "")
    ip = client_ip()
    is_bot, bot_name, is_vpn_like = classify(ip, user_agent)
    mode = get_mode()

    if mode == "force_human":
        served_page = "human"
    elif mode == "off":
        served_page = "human"
    elif mode == "block":
        served_page = "bot"
    else:
        served_page = "bot" if is_bot else "human"

    if is_bot:
        classification = "bot"
    elif is_vpn_like:
        classification = "human_vpn"
    else:
        classification = "human"

    log_visit(ip, user_agent, classification, bot_name, served_page, mode)

    template = "bot.html" if served_page == "bot" else "human.html"
    return render_template(template, cursos=COURSES, destaque=CURSOS_DESTAQUE), 200


@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if session.get("authed"):
        return redirect(url_for("painel"))

    error = None
    if request.method == "POST":
        check_csrf()
        ip = client_ip()
        if too_many_attempts(ip):
            error = "Muitas tentativas. Aguarde alguns minutos e tente novamente."
        else:
            password = request.form.get("password", "")[:MAX_PASSWORD_LENGTH]
            if check_password_hash(ADMIN_PASSWORD_HASH, password):
                clear_attempts(ip)
                session.clear()
                session["authed"] = True
                return redirect(url_for("painel"))
            record_failed_attempt(ip)
            error = "Senha incorreta."

    return render_template("admin.html", error=error, csrf_token=get_csrf_token())


@app.get("/painel")
@login_required
def painel():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    visits = conn.execute("SELECT * FROM visits ORDER BY id DESC LIMIT 300").fetchall()
    conn.close()
    return render_template(
        "painel.html", mode=get_mode(), visits=visits, csrf_token=get_csrf_token()
    )


@app.post("/painel/mode")
@login_required
def painel_set_mode():
    check_csrf()
    mode = request.form.get("mode", "")
    if mode in ("off", "auto", "block"):
        set_mode(mode)
    return redirect(url_for("painel"))


@app.post("/painel/force_human")
@login_required
def painel_force_human():
    check_csrf()
    set_mode("force_human")
    return redirect(url_for("painel"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5656)

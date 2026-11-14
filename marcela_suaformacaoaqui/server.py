import os
import sqlite3
import sys
import secrets
import time
from datetime import datetime, timezone
from functools import wraps

import requests
from flask import (
    Flask, render_template, render_template_string, request, redirect,
    url_for, session, abort, jsonify, make_response
)
from werkzeug.security import generate_password_hash, check_password_hash

from courses import COURSES, CURSOS_DESTAQUE
import contatos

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


TRACKING_DB_CONFIG = {
    "host": "localhost",
    "user": "victor",
    "password": "Scorpion@247866",
    "database": "comprardiploma_registros",
}


def get_tracking():
    """Le as tags de rastreio (GA4 / Google Ads / GTM) da tabela site_tracking (MySQL)."""
    try:
        import pymysql
        conn = pymysql.connect(
            **TRACKING_DB_CONFIG,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=3,
        )
        try:
            with conn.cursor() as c:
                c.execute(
                    "SELECT enabled, ga4_id, gads_id, gads_conv_label, gtm_id "
                    "FROM marcela_suaformacao_tracking WHERE id = 1"
                )
                row = c.fetchone() or {}
        finally:
            conn.close()
        return {
            "enabled": bool(row.get("enabled", 0)),
            "ga4_id": (row.get("ga4_id") or "").strip(),
            "gads_id": (row.get("gads_id") or "").strip(),
            "gads_label": (row.get("gads_conv_label") or "").strip(),
            "gtm_id": (row.get("gtm_id") or "").strip(),
        }
    except Exception:
        return {"enabled": False, "ga4_id": "", "gads_id": "", "gads_label": "", "gtm_id": ""}


def build_tracking_snippet(trk):
    """Monta o snippet GA4 / Google Ads / GTM a partir das tags salvas em settings."""
    if not trk.get("enabled"):
        return ""

    ga4_id = trk.get("ga4_id")
    gads_id = trk.get("gads_id")
    gads_label = trk.get("gads_label")
    gtm_id = trk.get("gtm_id")

    parts = []
    main_id = ga4_id or gads_id
    if main_id:
        parts.append(
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={main_id}"></script>'
        )
        lines = [
            "<script>",
            "  window.dataLayer = window.dataLayer || [];",
            "  function gtag(){dataLayer.push(arguments);}",
            "  gtag('js', new Date());",
        ]
        if ga4_id:
            lines.append(f"  gtag('config', '{ga4_id}');")
        if gads_id:
            lines.append(f"  gtag('config', '{gads_id}');")
        labels = [l.strip() for l in (gads_label or "").split(",") if l.strip()]
        if gads_id and labels:
            targets = [f"'{gads_id}/{label}'" for label in labels]
            send_to = targets[0] if len(targets) == 1 else "[" + ", ".join(targets) + "]"
        else:
            send_to = "null"
        lines.append(f"  window.__conversionSendTo = {send_to};")
        lines.append("</script>")
        parts.append("\n".join(lines))

    if gtm_id:
        parts.append(
            "<script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':new Date().getTime(),event:'gtm.js'});"
            "var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;"
            "j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);"
            f"}})(window,document,'script','dataLayer','{gtm_id}');</script>"
        )
        parts.append(
            f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={gtm_id}" '
            'height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>'
        )

    return "\n".join(parts)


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

    tracking_snippet = ""
    if template == "human.html":
        tracking_snippet = build_tracking_snippet(get_tracking())

    especialista = None
    if template == "human.html" and contatos.get_contato_source(DB_PATH) == "banco":
        especialista = contatos.escolher_especialista(
            ip, session.get("especialista_id")
        )
        if especialista:
            session["especialista_id"] = especialista["id"]

    html = render_template(
        template,
        cursos=COURSES,
        destaque=CURSOS_DESTAQUE,
        tracking_snippet=tracking_snippet,
        especialista=especialista,
    )
    html = contatos.aplicar_contato(html, especialista)

    # Marca invisivel para conferir, no ver-codigo-fonte, se a pagina veio do
    # servidor agora ou de um cache antigo.
    if template == "human.html":
        html += (
            "\n<!-- MARCA-CONTATO fonte=%s especialista=%s gerado=%s -->\n"
            % (
                contatos.get_contato_source(DB_PATH),
                especialista["id"] if especialista else "nenhum",
                datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            )
        )

    # A pagina humana carrega um contato que muda por visitante, entao nao pode
    # ficar guardada em cache de navegador nem de CDN (Cloudflare).
    resp = make_response(html, 200)
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"
    return resp


@app.get("/especialista_rr")
def especialista_rr():
    """Contato deste visitante em JSON (mesma escolha feita na pagina)."""
    if contatos.get_contato_source(DB_PATH) != "banco":
        return jsonify({"fonte": "fixo"})

    esp = contatos.escolher_especialista(client_ip(), session.get("especialista_id"))
    if not esp:
        return jsonify({"fonte": "banco", "erro": "sem_especialistas"})

    session["especialista_id"] = esp["id"]
    return jsonify({"fonte": "banco", **esp})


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
        "painel.html",
        mode=get_mode(),
        visits=visits,
        csrf_token=get_csrf_token(),
        contato_source=contatos.get_contato_source(DB_PATH),
        contato_total=len(contatos.listar_ativos()),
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


CONTATO_PAGE = """
<!doctype html>
<html lang="pt-br">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Origem do contato</title>
<style>
  body { margin:0; padding:32px 16px; background:#0f1115; color:#e8eaf0;
         font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif; }
  .box { max-width:640px; margin:0 auto; background:#171a21; border:1px solid #262b36;
         border-radius:12px; padding:28px; }
  h1 { margin:0 0 6px; font-size:20px; }
  .sub { margin:0 0 22px; color:#98a0b3; font-size:14px; }
  .opt { display:flex; gap:12px; align-items:flex-start; padding:16px;
         border:1px solid #2a3040; border-radius:10px; margin-bottom:12px;
         cursor:pointer; background:#12151c; }
  .opt.on { border-color:#3d7dfb; background:#131a27; }
  .opt input { margin-top:3px; }
  .opt strong { display:block; font-size:15px; margin-bottom:4px; }
  .opt small { color:#98a0b3; font-size:13px; line-height:1.5; display:block; }
  button { margin-top:8px; background:#3d7dfb; color:#fff; border:0; border-radius:8px;
           padding:11px 20px; font-size:14px; cursor:pointer; }
  .info { color:#98a0b3; font-size:13px; margin-top:20px; }
  .ok { color:#4ec98a; font-size:14px; margin-top:12px; }
  .warn { color:#e8b64c; font-size:13px; margin-top:12px; }
  .diag { margin-top:22px; padding:16px; border:1px solid #2a3040;
          border-radius:10px; background:#12151c; font-size:14px; }
  .diag ul { margin:10px 0; padding-left:20px; line-height:1.8; }
  .diag b { color:#4ec98a; }
  a { color:#7aa7ff; font-size:14px; }
</style>
</head>
<body>
<div class="box">
  <h1>Origem do contato</h1>
  <p class="sub">Define de onde o site tira o WhatsApp / Telegram mostrado ao visitante.</p>

  <form method="post">
    <input type="hidden" name="csrf_token" value="{{ csrf_token }}">

    <label class="opt {{ 'on' if fonte == 'fixo' else '' }}">
      <input type="radio" name="source" value="fixo" {{ 'checked' if fonte == 'fixo' else '' }}>
      <span>
        <strong>Fixo (o que ja esta na pagina)</strong>
        <small>Mantem exatamente o contato que hoje esta escrito no template. Nada muda.</small>
      </span>
    </label>

    <label class="opt {{ 'on' if fonte == 'banco' else '' }}">
      <input type="radio" name="source" value="banco" {{ 'checked' if fonte == 'banco' else '' }}>
      <span>
        <strong>Banco de dados (rodizio entre especialistas)</strong>
        <small>Puxa os contatos da tabela diretor_contatos, a mesma usada por
        suaformacaoaqui.com, e passa a bola para o proximo especialista a cada
        visitante novo. Quem ja entrou antes cai sempre no mesmo atendente
        (vinculo por sessao e por IP, valido por {{ ttl }} dias), para nao
        embaralhar o atendimento.</small>
      </span>
    </label>

    <button type="submit">Salvar</button>
  </form>

  {% if salvo %}<p class="ok">Alteracao salva.</p>{% endif %}

  <p class="info">Especialistas ativos no banco agora: <strong>{{ total }}</strong></p>
  {% if fonte == 'banco' and total == 0 %}
    <p class="warn">Nenhum especialista ativo no banco - enquanto isso a pagina
    continua mostrando o contato fixo do template.</p>
  {% endif %}

  {% if diag %}
  <!-- CONFERENCIA-DIAG -->
  <div class="diag">
    <strong>Conferencia rapida</strong>
    <p>Neste momento o servidor esta entregando, para o SEU acesso:</p>
    <ul>
      <li>especialista: <b>{{ diag.nome }}</b> (id {{ diag.id }})</li>
      <li>WhatsApp terminando em <b>{{ diag.wa_final }}</b></li>
      <li>Telegram: <b>{{ diag.tg }}</b></li>
    </ul>
    <p>Abra o site e compare com o botao de contato de la. Se o que aparece no
    site for diferente disto, a pagina que voce esta vendo veio de cache
    (Cloudflare), nao do servidor - e a correcao e dar Purge na Cloudflare.</p>
    <p style="color:#98a0b3">Gerado agora: {{ agora }}</p>
  </div>
  {% endif %}

  <p style="margin-top:24px"><a href="{{ url_for('painel') }}">Voltar ao painel</a></p>
</div>
</body>
</html>
"""


@app.route("/painel/contato", methods=["GET", "POST"])
@login_required
def painel_contato():
    salvo = False
    if request.method == "POST":
        check_csrf()
        source = request.form.get("source", "")
        if source in contatos.CONTATO_SOURCES:
            contatos.set_contato_source(DB_PATH, source)
            salvo = True
        # Quando a troca veio pelo botao do painel, volta para o painel.
        if request.form.get("voltar") == "painel":
            return redirect(url_for("painel"))

    diag = None
    if contatos.get_contato_source(DB_PATH) == "banco":
        esp = contatos.escolher_especialista(client_ip(), session.get("especialista_id"))
        if esp:
            wa = contatos.so_digitos(esp.get("whatsapp"))
            diag = {
                "id": esp["id"],
                "nome": esp.get("nome") or "-",
                "wa_final": wa[-4:] if wa else "(sem numero)",
                "tg": contatos.usuario_telegram(esp.get("telegram")) or "(sem telegram)",
            }

    return render_template_string(
        CONTATO_PAGE,
        diag=diag,
        agora=datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC"),
        fonte=contatos.get_contato_source(DB_PATH),
        total=len(contatos.listar_ativos()),
        ttl=contatos.BIND_TTL_DAYS,
        salvo=salvo,
        csrf_token=get_csrf_token(),
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5656)

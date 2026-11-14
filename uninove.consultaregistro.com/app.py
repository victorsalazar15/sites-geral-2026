from flask import Flask, request, render_template, send_file, abort, make_response
import pymysql
import re
import requests
import os
import time
from datetime import datetime, date


app = Flask(__name__, static_folder='static', static_url_path='/static')
app.secret_key = os.urandom(32)

# =============================================================================
# CONFIG
# =============================================================================
WHITELIST_IPS = {
    "127.0.0.1",
    "187.77.243.126"
}

IPQUALITYSCORE_KEY = "9PBU3RZDmlWBG2aDLAFI1WpqKyNWSIC0"
IPQS_FRAUD_THRESHOLD = 90

IPQS_CACHE = {}
IPQS_CACHE_TTL = 900

REQUEST_COUNTER = {}
REQUEST_WINDOW = 60
REQUEST_LIMIT = 120

ALLOWED_COUNTRIES = ["BR"]

HONEYPOT_FIELD = "company"

# =============================================================================
# ASN CLOUD
# =============================================================================

DATACENTER_ASNS = {
16509,14618,15169,8075,14061,16276,24940,20473,13335,63949
}

# =============================================================================
# USER AGENTS
# =============================================================================

BOT_UA_PATTERNS = [
'googlebot','googleother','adsbot-google','mediapartners-google',
'bingbot','msnbot','adidxbot','slurp','duckduckbot','baiduspider','yandex',
'facebookexternalhit','facebot','fbav','fban','fb_iab',
'ahrefsbot','semrushbot','mj12bot','dotbot','rogerbot','blexbot',
'petalbot','sogou','exabot','ia_archiver','archive.org_bot',
'bot','crawler','spider','scanner',
'wget','curl','libcurl',
'python-requests','python-urllib','java','okhttp','go-http-client',
'axios','node-fetch','fetch','httpclient','httpx',
'scrapy','mechanize','phantomjs','headless'
]

AUTOMATION_PATTERNS = [
'selenium','phantomjs','headless','puppeteer','playwright',
'chromedriver','geckodriver'
]

SCANNER_PATTERNS = [
'zgrab','censys','shodan','nikto','masscan','nessus',
'openvas','qualys','acunetix','nmap','zmap'
]

REQUIRED_BROWSER_HEADERS = [
'Accept','Accept-Language','Sec-Fetch-Site','Sec-Fetch-Mode','Sec-Fetch-Dest'
]

# =============================================================================
# DATABASE
# =============================================================================

VPS_DB = {
'host':'localhost',
'port':3306,
'user':'victor',
'password':'Scorpion@247866',
'database':'comprardiploma_registros'
}

LOCAL_DB = {
'host':'localhost',
'port':3306,
'user':'root',
'password':'',
'database':'scorpion'
}

def _test_connection(cfg):

    try:
        conn = pymysql.connect(
            host=cfg['host'],
            port=cfg['port'],
            user=cfg['user'],
            password=cfg['password'],
            database=cfg['database'],
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=5
        )
        conn.close()
        return True
    except:
        return False


DB_CONFIG=None

if _test_connection(VPS_DB):
    DB_CONFIG=VPS_DB
    print("[DB] VPS conectado")

elif _test_connection(LOCAL_DB):
    DB_CONFIG=LOCAL_DB
    print("[DB] LOCAL conectado")

else:
    raise RuntimeError("Nenhum banco disponível")

DB_CONFIG.update({
'charset':'utf8mb4',
'cursorclass':pymysql.cursors.DictCursor
})

def get_db():
    return pymysql.connect(**DB_CONFIG)

# =============================================================================
# LOG
# =============================================================================

def log_access(ip,ua,tipo,motivo=''):

    ts=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    ua_short=ua[:120] if len(ua)<120 else ua[:120]+"..."

    print(f"[{ts}] IP={ip} | UA={ua_short} | {tipo} | {motivo}")

# =============================================================================
# RATE LIMIT
# =============================================================================

def check_rate_limit(ip):

    now=time.time()

    if ip not in REQUEST_COUNTER:
        REQUEST_COUNTER[ip]=[]

    REQUEST_COUNTER[ip]=[
        t for t in REQUEST_COUNTER[ip]
        if now-t < REQUEST_WINDOW
    ]

    REQUEST_COUNTER[ip].append(now)

    return len(REQUEST_COUNTER[ip]) > REQUEST_LIMIT


# Correção das datas =======================================================

def strftime_filter(value, format='%d/%m/%Y'):
    """Filtro Jinja para formatar datas no padrão brasileiro DD/MM/AAAA"""
    if value is None:
        return None
    # Se for datetime ou date
    if isinstance(value, (datetime, date)):
        return value.strftime(format)
    # Se for string (ex: '2026-03-12' ou '12/03/2026')
    if isinstance(value, str):
        value = value.strip()
        # Tenta formatos comuns
        for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%Y-%m-%d %H:%M:%S'):
            try:
                dt = datetime.strptime(value, fmt)
                return dt.strftime(format)
            except ValueError:
                continue
    # Se não conseguiu converter, retorna o valor original
    return value

# Registra o filtro (faça isso ANTES de qualquer rota)
app.jinja_env.filters['strftime'] = strftime_filter


# =============================================================================
# IPQS
# =============================================================================

def check_ipqs(ip):

    now=time.time()

    if ip in IPQS_CACHE:

        data,ts=IPQS_CACHE[ip]

        if now-ts < IPQS_CACHE_TTL:
            return data

    try:

        r=requests.get(
            f"https://www.ipqualityscore.com/api/json/ip/{IPQUALITYSCORE_KEY}/{ip}",
            timeout=4,
            params={"strictness":1}
        ).json()

        IPQS_CACHE[ip]=(r,now)

        return r

    except:

        return {}

# =============================================================================
# BOT DETECTION
# =============================================================================

def is_bot_or_server():

    ip = get_real_ip() or "0.0.0.0"
    ua = (request.user_agent.string or "").lower()

    # 🔥 WHITELIST
    if ip in WHITELIST_IPS:
        log_access(ip, ua, "WHITELIST")
        return False

    # 🔥 LOCALHOST
    if ip.startswith("127.") or ip == "localhost":
        return False

    score = 0
    motivos = []

    # =========================
    # RATE LIMIT
    # =========================
    if check_rate_limit(ip):
        score += 3
        motivos.append("rate limit")

    # =========================
    # SCANNERS
    # =========================
    if any(p in ua for p in SCANNER_PATTERNS):
        score += 5
        motivos.append("scanner")

    # =========================
    # AUTOMAÇÃO
    # =========================
    if any(p in ua for p in AUTOMATION_PATTERNS):
        score += 5
        motivos.append("automation")

    # =========================
    # BOT UA (leve)
    # =========================
    if any(p in ua for p in BOT_UA_PATTERNS) and not any(b in ua for b in ["chrome","safari","firefox"]):
        score += 2
        motivos.append("crawler")

    # =========================
    # HONEYPOT
    # =========================
    if request.form.get(HONEYPOT_FIELD):
        score += 5
        motivos.append("honeypot")

    # =========================
    # MÉTODO SUSPEITO
    # =========================
    if request.method == "TRACE":
        score += 3
        motivos.append("metodo suspeito")

    # =========================
    # HEADERS DE NAVEGADOR
    # =========================
    missing_headers = [
        h for h in REQUIRED_BROWSER_HEADERS
        if not request.headers.get(h)
    ]

    if len(missing_headers) >= 3:
        score += 2
        motivos.append("headers faltando")

    # =========================
    # IP QUALITY SCORE
    # =========================
    data = check_ipqs(ip)

    fraud_score = data.get("fraud_score", 0)

    if fraud_score >= 90:
        score += 4
        motivos.append(f"fraud alto ({fraud_score})")

    elif fraud_score >= 75:
        score += 2
        motivos.append(f"fraud medio ({fraud_score})")

    # abuso recente (leve)
    if data.get("recent_abuse"):
        score += 1
        motivos.append("recent abuse")

    # bot confirmado
    if data.get("bot_status") or data.get("is_crawler"):
        score += 4
        motivos.append("crawler confirmado")

    # =========================
    # PAÍS
    # =========================
    country = data.get("country_code")

    if country and country not in ALLOWED_COUNTRIES:
        score += 2
        motivos.append("fora do pais")

    if not ua:
        score += 5
        motivos.append("sem user-agent")

    if ip == "0.0.0.0":
        score += 3
        motivos.append("ip invalido")

    if request.method == "POST":
        score += 1

    # =========================
    # DECISÃO FINAL
    # =========================
    if score >= 6:
        log_access(ip, ua, "BLOQUEADO", f"{score} | " + "; ".join(motivos))
        return True

    elif score >= 3:
        log_access(ip, ua, "SUSPEITO", f"{score} | " + "; ".join(motivos))
        return False

    else:
        log_access(ip, ua, "HUMANO")
        return False


# Correção do IP real considerando proxies e Cloudflare
def get_real_ip():
    if request.headers.get("CF-Connecting-IP"):
        return request.headers.get("CF-Connecting-IP")

    if request.headers.get("X-Forwarded-For"):
        return request.headers.get("X-Forwarded-For").split(",")[0].strip()

    return request.remote_addr

# =============================================================================
# MIDDLEWARE
# =============================================================================

@app.before_request
def bot_blocker():

    if request.path.startswith("/static/"):
        return

    if request.path in ["/favicon.ico","/robots.txt"]:
        return

    if is_bot_or_server():

        resp=make_response(render_template("fake.html"),200)

        resp.headers["X-Robots-Tag"]="noindex, nofollow"
        resp.headers["Cache-Control"]="no-store"

        return resp

# =============================================================================
# SECURITY HEADERS
# =============================================================================

@app.after_request
def security_headers(resp):

    resp.headers["X-Content-Type-Options"]="nosniff"
    resp.headers["X-Frame-Options"]="DENY"
    resp.headers["Referrer-Policy"]="strict-origin"

    return resp

# =============================================================================
# ROUTES
# =============================================================================

@app.route("/")
@app.route("/consulta-diploma")
def consulta_diploma():

    return render_template("index.html")

# =============================================================================

@app.route("/resultado",methods=["GET"])
def resultado():

    codigo=request.args.get("codigo","").strip()

    if not codigo:
        return render_template("resultado.html",error="Código não informado")

    codigo_upper=codigo.upper()

    template="resultado_tec.html" if re.match(r'^TEC',codigo_upper) else "resultado.html"

    try:

        db=get_db()

        with db.cursor() as cursor:

            cursor.execute("""
            SELECT
                dg.nome_completo AS nome,
                dg.documento_valor AS cpf,
                dg.data_nascimento,
                dg.cidade_nascimento AS naturalidade,
                dg.nome_curso,
                dg.data_inicio,
                dg.data_fim_curso_superior AS data_fim,
                dg.data_colecao_grau AS data_colacao,
                dg.data_expedicao,
                dg.reconhecimento_mec_curso,
                dg.arquivo_diploma,
                dg.arquivo_historico,
                dg.arquivo_declaracao,
                dg.arquivo_xml,
                dg.status_diploma AS status_registro,
                dg.sexo,
                dg.nome_instituicao,
                dg.endereco_instituicao,
                dg.reconhecimento_mec_instituicao,
                db.rg
            FROM dados_global dg
            LEFT JOIN doc_br db ON db.dados_id = dg.id
            WHERE dg.codigo_consulta=%s
            LIMIT 1
            """,(codigo,))

            aluno=cursor.fetchone()

        db.close()

        if not aluno:

            return render_template(
                template,
                error="Código de consulta não encontrado"
            )

        return render_template(
            template,
            aluno=aluno,
            code=codigo
        )

    except Exception as e:

        print("Erro DB:",e)

        return render_template(
            template,
            error="Erro interno na consulta"
        )

# =============================================================================
# DOWNLOAD
# =============================================================================

@app.route("/download")
def download():

    arquivo=request.args.get("arquivo")
    tipo=request.args.get("tipo")

    if not arquivo or not tipo:
        abort(400)

    path=os.path.join(app.root_path,"uploads",arquivo)

    if not os.path.exists(path):
        abort(404)

    return send_file(
        path,
        as_attachment=True,
        download_name=f"{tipo}_{arquivo}",
        mimetype="application/octet-stream"
    )

# =============================================================================

if __name__=="__main__":

    print("Servidor rodando")

    app.run(host="0.0.0.0",port=5858,debug=True)
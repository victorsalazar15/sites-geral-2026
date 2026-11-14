from functools import wraps
import os
import time
import requests
import pymysql
import bcrypt
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import secure_filename

from uuid import uuid4
from flask import make_response

from flask import (
    Flask, request, render_template, session, redirect, url_for,
    jsonify, send_from_directory, send_file, abort, Response, make_response
)
from routes.conteudo_privado import conteudo_privado_bp
from routes.redirects import redirects_bp
from routes.sessoes import sessoes_bp

# -----------------------------------------------------------------------------
# App / Base
# -----------------------------------------------------------------------------
app = Flask(__name__, static_folder='static', static_url_path='/static')
app.secret_key = 'super_chave_247866'

app.register_blueprint(conteudo_privado_bp)
app.register_blueprint(redirects_bp)
app.register_blueprint(sessoes_bp)
# ✅ Corrige problemas de host/redirecionamento
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_host=1)

# -----------------------------------------------------------------------------
# Config
# -----------------------------------------------------------------------------
IPQUALITYSCORE_KEY = '9PBU3RZDmlWBG2aDLAFI1WpqKyNWSIC0'

# 🔥 Todos esses valores ficam em LOWERCASE
ROBO_UAS = [
    # Google / Search / Ads / Outros crawlers Google
    'googlebot',
    'google-ads',
    'google-ads-creatives-assistant',
    'google-ads-creatives',
    'google-ads-conversions',
    'googleads',
    'adsbot-google',
    'mediapartners-google',
    'googlebot-image',
    'google-structured-data-testing-tool',
    'google-page-speed',
    'google-inspectiontool',
    'google-safety',
    'google-xrawler',
    'googleother',

    # Meta / Facebook
    'facebookexternalhit',
    'facebot',
    'fbav',
    'fban',
    'fb_iab',

    # Bing / Microsoft
    'bingbot',
    'msnbot',
    'adidxbot',

    # Yahoo
    'slurp',

    # DuckDuckGo
    'duckduckbot',

    # Baidu
    'baiduspider',

    # Yandex
    'yandexbot',

    # LinkedIn
    'linkedinbot',

    # Cloudflare
    'cloudflare',
    'cf-network',

    # Outros crawlers conhecidos
    'ia_archiver',
    'semrush',
    'mj12bot',
    'ahrefsbot',
    'dotbot',
    'petalbot',
    'sogou',
    'qwantbot',
]

# Assinaturas de User-Agent que são claramente script / client
UA_BOT_EXTRA = [
    'curl',
    'wget',
    'python-requests',
    'httpclient',
    'libwww-perl',
    'java/',
    'okhttp',
    'go-http-client',
    'powershell',
    'http.rb',
    'axios',
    'node-fetch',
    'aiohttp',
    'java-http',
    'go-http-client/1.1',
]

# Assinaturas específicas de Google Ads / ferramentas de conversão
UA_GOOGLE_ADS = [
    'google-ads',
    'google-ads-creatives-assistant',
    'google-ads-creatives',
    'google-ads-conversions',
    'googleads',
    'adsbot-google',
    'googleother',
]

# ------------------------------------------
# LPs “padrão” por idioma/variação
# URL final: /<slug>.html (ex.: /padrao-en.html)
# ------------------------------------------
LP_SLUGS = {
    # idiomas
    "padrao-pt":    "padroes/padrao-pt.html",      # pt-BR
    "padrao-ptpt":  "padroes/padrao-ptpt.html",    # pt-PT
    "padrao-es":    "padroes/padrao-es.html",
    "padrao-en":    "padroes/padrao-en.html",
    "padrao-it":    "padroes/padrao-it.html",

    # variações livres (A/B etc.)
    "padrao-1":     "padroes/padrao-1.html",
    "padrao-2":     "padroes/padrao-2.html",
}

def _ua_str() -> str:
    return (request.headers.get('User-Agent') or "").lower()

def _is_bot_req():
    """Detecção rápida de BOT sem IPQS (usada em LP e rotas simples)."""
    ua = _ua_str()
    if not ua:
        return True  # UA vazio é bem suspeito

    if any(b in ua for b in ROBO_UAS):
        return True

    if any(x in ua for x in UA_BOT_EXTRA):
        return True

    if any(x in ua for x in UA_GOOGLE_ADS):
        return True

    return False

# -----------------------------------------------------------------------------
# BD
# -----------------------------------------------------------------------------
def get_db():
    configs = [
        {
            "host": os.getenv("DB_HOST_LOCAL", "localhost"),
            "user": os.getenv("DB_USER_LOCAL", "root"),
            "password": os.getenv("DB_PASS_LOCAL", ""),
            "database": os.getenv("DB_NAME_LOCAL", "scorpion"),
        },
        {
            "host": os.getenv("DB_HOST_VPS", "localhost"),
            "user": os.getenv("DB_USER_VPS", "victor"),
            "password": os.getenv("DB_PASS_VPS", "Scorpion@247866"),
            "database": os.getenv("DB_NAME_VPS", "comprardiploma_registros"),
        }
    ]

    for cfg in configs:
        try:
            conn = pymysql.connect(
                **cfg,
                charset='utf8mb4',
                cursorclass=pymysql.cursors.DictCursor,
                connect_timeout=3
            )
            print(f"✅ Conectado em {cfg['database']}")
            return conn
        except Exception as e:
            print(f"⚠️ Falha em {cfg['database']}:", e)

    raise Exception("❌ Nenhum banco disponível")

# -----------------------------------------------------------------------------
# Tracking (GA4 / Google Ads / GTM)
# -----------------------------------------------------------------------------
def get_tracking_from_db():
    """Busca IDs e o LABEL global de conversão (Ads) do banco (site_tracking, id=1)."""
    try:
        db = get_db()
        with db.cursor() as c:
            c.execute("""
                SELECT enabled, ga4_id, gads_id, gads_conv_label, gtm_id
                FROM site_tracking WHERE id=1
            """)
            row = c.fetchone() or {}
        db.close()
        return {
            "enabled": bool(row.get("enabled", 0)),
            "ga4":   (row.get("ga4_id") or "").strip(),
            "gads":  (row.get("gads_id") or "").strip(),
            "label": (row.get("gads_conv_label") or "").strip(),   # LABEL
            "gtm":   (row.get("gtm_id") or "").strip(),
        }
    except Exception:
        return {"enabled": False, "ga4": "", "gads": "", "label": "", "gtm": ""}

def _split_ids(s: str):
    """
    Divide string por vírgula/linha/espaço e normaliza.
    Aceita: 'G-AAA, G-BBB', 'G-AAA\nG-BBB', 'G-AAA G-BBB'
    """
    if not s:
        return []
    raw = [x.strip() for x in s.replace(',', '\n').replace(' ', '\n').split('\n')]
    return [x for x in raw if x]

def _join_ids(lst):
    """Salva sempre como linhas (um por linha)."""
    return '\n'.join(sorted(set([x.strip() for x in lst if x.strip()])))

def build_tracking_snippet(trk: dict) -> str:
    """
    Monta GA4 / Google Ads / GTM a partir dos IDs do banco.
    Se houver Google Ads + label, dispara a conversão de pageview na carga.
    """
    if not trk.get("enabled"):
        return ""

    ga4_list  = _split_ids(trk.get("ga4") or "")
    ads_list  = _split_ids(trk.get("gads") or "")
    gtm_list  = _split_ids(trk.get("gtm") or "")
    conv_label = (trk.get("label") or "").strip()

    parts = []

    # 1) Google tag (gtag.js) – 1 include
    main_id = ga4_list[0] if ga4_list else (ads_list[0] if ads_list else None)
    if main_id:
        parts.append(
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={main_id}"></script>'
        )
        base = [
            "<script>",
            "  window.dataLayer = window.dataLayer || [];",
            "  function gtag(){dataLayer.push(arguments);} ",
            "  gtag('js', new Date());"
        ]
        # GA4 configs
        for gid in ga4_list:
            base.append(f"  gtag('config', '{gid}');")
        # Google Ads configs
        for aid in ads_list:
            base.append(f"  gtag('config', '{aid}');")
        # Disparo de conversão de pageview (Ads + label)
        if ads_list and conv_label:
            for aid in ads_list:
                base.append(
                    f"  gtag('event', 'conversion', {{ 'send_to': '{aid}/{conv_label}' }});"
                )
        base.append("</script>")
        parts.append("\n".join(base))

    # 2) Google Tag Manager
    for gtm in gtm_list:
        parts.append(
            "<script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':new Date().getTime(),event:'gtm.js'});"
            "var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;"
            "j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);"
            f"}})(window,document,'script','dataLayer','{gtm}');</script>"
        )
        parts.append(
            f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={gtm}" height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>'
        )

    return "\n".join(parts)

# ----------------------- Idioma (helpers) -----------------------
LANG_BY_COUNTRY = {
    "PT": "pt-PT", "BR": "pt-BR",
    "ES": "es", "MX": "es", "AR": "es", "CO": "es", "CL": "es", "PE": "es",
    "US": "en", "GB": "en", "IE": "en", "CA": "en", "AU": "en", "NZ": "en",
    "IT": "it",
}

def _normalize_lang(l: str | None) -> str | None:
    l = (l or "").lower()
    if l.startswith("pt-pt"):
        return "pt-PT"
    if l.startswith("pt-br"):
        return "pt-BR"
    if l == "pt" or l.startswith("pt"):
        return "pt-BR"
    if l.startswith("es"):
        return "es"
    if l.startswith("en"):
        return "en"
    if l.startswith("it"):
        return "it"
    return None

def get_lang() -> str:
    """Resolve o idioma preferido sem depender de ?lang=, usando sessão/headers/país."""
    # 1) Querystring
    q = _normalize_lang(request.args.get("lang"))
    if q:
        session['lang'] = q
        return q

    # 2) Sessão
    s = _normalize_lang(session.get('lang'))
    if s:
        return s

    # 3) Accept-Language
    al_first = (request.headers.get("Accept-Language", "") or "").split(",")[0].strip()
    al = _normalize_lang(al_first)
    if al:
        return al

    # 4) País salvo na sessão
    cc = (session.get("country_code") or "").upper()
    if cc and LANG_BY_COUNTRY.get(cc):
        by_cc = _normalize_lang(LANG_BY_COUNTRY[cc])
        if by_cc:
            return by_cc

    # 5) Fallback
    return "es"

# --- Persistir idioma escolhido no seletor (sessão) ---
@app.route('/set_lang', methods=['POST'])
def set_lang():
    try:
        payload = request.get_json(silent=True) or {}
        raw = (payload.get('lang') or request.form.get('lang') or '').strip().lower()
        lang = _normalize_lang(raw)
        if not lang:
            return jsonify({"ok": False, "erro": "lang inválido"}), 400
        session['lang'] = lang
        return jsonify({"ok": True, "lang": lang})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500

# -----------------------------------------------------------------------------
# SEO / Robots
# -----------------------------------------------------------------------------
CANONICAL_PATHS = {'/', '/politica-de-privacidade', '/sitemap.xml', '/robots.txt'}

@app.after_request
def add_noindex(response):
    # Se a rota já definiu X-Robots-Tag, não sobrescreve.
    if response.headers.get("X-Robots-Tag"):
        return response

    # Libera index apenas para sitemap/robots e páginas canônicas
    if request.path in CANONICAL_PATHS:
        response.headers["X-Robots-Tag"] = "all" if request.path == '/sitemap.xml' else "index, follow"
    else:
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response

@app.route('/sitemap.xml')
def sitemap_xml():
    base = request.url_root.rstrip('/')
    today = time.strftime('%Y-%m-%d')

    urls = [
        {
            "loc": f"{base}/",
            "lastmod": today,
            "changefreq": "daily",
            "priority": "1.0",
        },
        {
            "loc": f"{base}/politica-de-privacidade",
            "lastmod": today,
            "changefreq": "yearly",
            "priority": "0.2",
        },
    ]

    # Adiciona TODAS as LPs “padrão”
    for slug in LP_SLUGS.keys():
        urls.append({
            "loc": f"{base}/{slug}.html",
            "lastmod": today,
            "changefreq": "weekly",
            "priority": "0.6",
        })

    parts = []
    for u in urls:
        parts.append(
            f"""  <url>
    <loc>{u["loc"]}</loc>
    <lastmod>{u["lastmod"]}</lastmod>
    <changefreq>{u["changefreq"]}</changefreq>
    <priority>{u["priority"]}</priority>
  </url>"""
        )

    body = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{chr(10).join(parts)}
</urlset>"""

    resp = Response(body, mimetype='application/xml')
    resp.headers['X-Robots-Tag'] = 'all'
    return resp

@app.route('/robots.txt')
def robots_txt():
    base = request.url_root.rstrip('/')
    body = f"""User-agent: *
Allow: /

Sitemap: {base}/sitemap.xml
"""
    return Response(body, mimetype='text/plain')

# -----------------------------------------------------------------------------
# Registro de Acessos
# -----------------------------------------------------------------------------
def registrar_acesso(ip, agente, tipo, cidade, estado, pais):
    """Grava o acesso já com o tipo FINAL (humano, robo, bloqueado, *_nao_autorizado)."""
    try:
        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("""
                INSERT INTO diretor_ips_acessos (ip, agente, tipo, cidade, estado, pais)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (ip, agente, tipo, cidade, estado, pais))
        db.commit()
        db.close()
    except Exception:
        pass


# -----------------------------------------------------------------------------
# Router principal
# -----------------------------------------------------------------------------
@app.route('/')
def roteador():
    ip = request.remote_addr or '0.0.0.0'
    agente = request.headers.get('User-Agent', '') or ''
    agente_lower = agente.lower()

    # -------------------------
    # STATUS INICIAL
    # -------------------------
    is_bot = False
    is_blocked = False
    is_authorized = False
    tipo_log = 'humano'

    # -------------------------
    # 1) BOT por User-Agent
    # -------------------------
    ua_bot_list = any(bot in agente_lower for bot in ROBO_UAS)
    ua_bot_extra = any(x in agente_lower for x in UA_BOT_EXTRA)
    ua_google_ads = any(x in agente_lower for x in UA_GOOGLE_ADS)

    # Tudo que é claramente Google Ads / Creatives / Conversions é BOT
    if ua_google_ads:
        is_bot = True
    else:
        is_bot = ua_bot_list or ua_bot_extra

    # -------------------------
    # 2) GEO-IP
    # -------------------------
    cidade = estado = pais = 'Indefinido'
    country_code = ''
    try:
        geo = requests.get(
            f"http://ip-api.com/json/{ip}?fields=status,country,countryCode,regionName,city",
            timeout=2
        ).json()
        if geo.get('status') == 'success':
            cidade = geo.get('city', cidade)
            estado = geo.get('regionName', estado)
            pais = geo.get('country', pais)
            country_code = (geo.get('countryCode') or '').upper()
    except Exception:
        pass

    session['country_code'] = country_code or session.get('country_code')
    session['country_name'] = pais or session.get('country_name')
    if not session.get('lang'):
        session['lang'] = get_lang()
    session['lead_lang'] = session.get('lang') or get_lang()

    GDPR_COUNTRIES = {
        'AT','BE','BG','HR','CY','CZ','DK','EE','FI','FR','DE','GR','HU','IE','IT',
        'LV','LT','LU','MT','NL','PL','PT','RO','SK','SI','ES','SE','IS','LI','NO','GB'
    }
    is_gdpr_region = country_code in GDPR_COUNTRIES

    # -------------------------
    # 3) BLOQUEADO / AUTORIZADO
    # -------------------------
    try:
        prefixo = '.'.join(ip.split('.')[:3])

        db = get_db()
        with db.cursor() as cursor:
            # BLOQUEADO
            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM diretor_ips_bloqueados
                WHERE ip = %s OR %s LIKE CONCAT(ip, '.%%')
            """, (ip, ip))
            is_blocked = cursor.fetchone()['total'] > 0

            # AUTORIZADO
            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM diretor_ips_autorizados
                WHERE prefixo = %s
            """, (prefixo,))
            is_authorized = cursor.fetchone()['total'] > 0

        db.close()

    except Exception:
        is_blocked = False
        is_authorized = False

    # -------------------------
    # 4) IPQUALITYSCORE
    # -------------------------
    is_vpn_like = False  # VPN / Proxy / Tor
    try:
        if not is_blocked:
            qparams = {
                'user_agent': agente,
                'strictness': 1,
                'allow_public_access_points': 'true',
                'lighter_penalties': 'false'
            }
            resp = requests.get(
                f'https://www.ipqualityscore.com/api/json/ip/{IPQUALITYSCORE_KEY}/{ip}',
                params=qparams,
                timeout=3
            ).json()

            if resp.get('success'):
                # VPN/Proxy/Tor = humano_vpn (aceito)
                if any([resp.get('vpn'), resp.get('proxy'), resp.get('tor')]):
                    is_vpn_like = True

                ipqs_thinks_bot = False
                if resp.get('is_crawler') or resp.get('bot_status'):
                    ipqs_thinks_bot = True

                if ipqs_thinks_bot:
                    # Se for navegador de gente, NÃO converte pra bot
                    browser_like = any(x in agente_lower for x in (
                        'mozilla', 'chrome', 'safari', 'firefox', 'edg/', 'opera'
                    ))
                    if is_bot:
                        # já era bot por UA -> continua bot
                        pass
                    elif browser_like:
                        # VPN/Tor/Proxy com navegador -> humano
                        pass
                    else:
                        # UA tosco + IPQS dizendo crawler -> bot
                        is_bot = True
    except Exception:
        pass

    # -------------------------
    # 5) MODO DO SISTEMA
    # -------------------------
    modo = 'bloquear'
    try:
        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("SELECT modo FROM diretor_configuracao_acesso WHERE id = 1")
            row = cursor.fetchone()
            if row:
                modo = row['modo']
        db.close()
    except Exception:
        pass

    # -------------------------
    # 6) TRACKING (somente humano)
    # -------------------------
    tracking = get_tracking_from_db()
    tracking_snippet = ""
    if tracking.get("enabled") and not is_bot:
        tracking_snippet = build_tracking_snippet(tracking)

    ctx = dict(
        tracking_snippet=tracking_snippet,
        is_bot=is_bot,
        gdpr_region=is_gdpr_region,
        country_code=country_code,
        tipo=None
    )

    # -------------------------
    # 7) DECISÃO FINAL
    # -------------------------
    destino = 'alternativo'  # default: humano liberado

    # 1) IP BLOQUEADO → sempre padrão
    if is_blocked:
        destino = 'padrao'
        tipo_log = 'bloqueado'

    # 2) modo permitir → tudo vai pra alternativo (até bot)
    elif modo == 'permitir':
        destino = 'alternativo'
        tipo_log = 'robo' if is_bot else ('humano_vpn' if is_vpn_like else 'humano')

    # 3) modo bloqueado → tudo pra padrão
    elif modo == 'bloqueado':
        destino = 'padrao'
        tipo_log = 'bot_nao_autorizado' if is_bot else 'humano_nao_autorizado'

    # 4) modo automático
    elif modo == 'automatico':
        if is_bot:
            # bot NUNCA entra na alternativa
            destino = 'padrao'
            tipo_log = 'bot_nao_autorizado'
        elif is_blocked:
            # redundante (já tratado em cima), mas deixo explícito
            destino = 'padrao'
            tipo_log = 'bloqueado'
        else:
            # 👉 qualquer humano que não está bloqueado vai pra alternativa
            destino = 'alternativo'
            tipo_log = 'humano_vpn' if is_vpn_like else 'humano'

    # 5) fallback (qualquer modo esquisito) → trata como humano liberado
    else:
        destino = 'alternativo'
        tipo_log = 'humano'

    ctx["tipo"] = tipo_log

    # -------------------------
    # 8) LOG
    # -------------------------
    registrar_acesso(ip, agente, tipo_log, cidade, estado, pais)

    # -------------------------
    # 9) RENDER
    # -------------------------
    if destino == 'padrao':
        return render_template('padrao.html', **ctx)
    else:
        return render_template('alternativo.html', **ctx)


# ------------------------------------------ # Rota AJAX de PING da página padrão/blog # ------------------------------------------
@app.route('/ping_padrao', methods=['POST'])
def ping_padrao():
    """
    Usado pela PÁGINA PADRÃO/BLOG para:
      - registrar o acesso no diretor_ips_acessos
      - reaproveitar a mesma lógica de decisão (bot/humano/vpn/bloqueado)
      - opcionalmente mandar o cliente para a LP alternativa
    """
    ip = (request.headers.get('X-Forwarded-For') or '').split(',')[0].strip() \
         or request.remote_addr or '0.0.0.0'
    agente = request.headers.get('User-Agent', '') or ''
    agente_lower = agente.lower()

    # -------------------------
    # 1) Detecta BOT por User-Agent
    # -------------------------
    ua_bot_list = any(bot in agente_lower for bot in ROBO_UAS)
    ua_bot_extra = any(x in agente_lower for x in (
        'curl', 'wget', 'python-requests', 'httpclient',
        'libwww-perl', 'java/', 'okhttp',
        'go-http-client', 'powershell', 'http.rb',
        'axios', 'node-fetch', 'aiohttp', 'java-http'
    ))
    is_bot = ua_bot_list or ua_bot_extra

    # -------------------------
    # 2) GEO-IP
    # -------------------------
    cidade = estado = pais = 'Indefinido'
    country_code = ''
    try:
        geo = requests.get(
            f"http://ip-api.com/json/{ip}?fields=status,country,countryCode,regionName,city",
            timeout=2
        ).json()
        if geo.get('status') == 'success':
            cidade = geo.get('city', cidade)
            estado = geo.get('regionName', estado)
            pais = geo.get('country', pais)
            country_code = (geo.get('countryCode') or '').upper()
    except Exception:
        pass

    GDPR_COUNTRIES = {
        'AT','BE','BG','HR','CY','CZ','DK','EE','FI','FR','DE','GR','HU','IE','IT',
        'LV','LT','LU','MT','NL','PL','PT','RO','SK','SI','ES','SE','IS','LI','NO','GB'
    }
    is_gdpr_region = country_code in GDPR_COUNTRIES

    # -------------------------
    # 3) BLOQUEADO / AUTORIZADO
    # -------------------------
    is_blocked = False
    is_authorized = False
    try:
        prefixo = '.'.join(ip.split('.')[:3])
        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM diretor_ips_bloqueados
                WHERE ip = %s OR %s LIKE CONCAT(ip, '.%%')
            """, (ip, ip))
            is_blocked = cursor.fetchone()['total'] > 0

            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM diretor_ips_autorizados
                WHERE prefixo = %s
            """, (prefixo,))
            is_authorized = cursor.fetchone()['total'] > 0
        db.close()
    except Exception:
        is_blocked = False
        is_authorized = False

    # -------------------------
    # 4) IPQUALITYSCORE (VPN/Proxy/Tor)
    # -------------------------
    is_vpn_like = False
    try:
        if not is_blocked:
            qparams = {
                'user_agent': agente,
                'strictness': 1,
                'allow_public_access_points': 'true',
                'lighter_penalties': 'false'
            }
            resp = requests.get(
                f'https://www.ipqualityscore.com/api/json/ip/{IPQUALITYSCORE_KEY}/{ip}',
                params=qparams,
                timeout=3
            ).json()
            if resp.get('success'):
                if any([resp.get('vpn'), resp.get('proxy'), resp.get('tor')]):
                    is_vpn_like = True

                ipqs_thinks_bot = False
                if resp.get('is_crawler') or resp.get('bot_status'):
                    ipqs_thinks_bot = True

                browser_like = any(x in agente_lower for x in (
                    'mozilla', 'chrome', 'safari', 'firefox', 'edg/', 'opera'
                ))

                if ipqs_thinks_bot:
                    if is_bot:
                        pass
                    elif browser_like:
                        # Navegador real (inclusive VPN/Tor): tratamos como humano
                        pass
                    else:
                        is_bot = True
    except Exception:
        pass

    # -------------------------
    # 5) MODO DO SISTEMA
    # -------------------------
    modo = 'bloquear'
    try:
        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("SELECT modo FROM diretor_configuracao_acesso WHERE id = 1")
            row = cursor.fetchone()
            if row and row.get('modo'):
                modo = row['modo']
        db.close()
    except Exception:
        pass

    # -------------------------
    # 6) DECISÃO FINAL
    # -------------------------
    destino = 'alternativo'
    tipo_log = 'humano'

    # 1) IP BLOQUEADO → sempre padrão
    if is_blocked:
        destino = 'padrao'
        tipo_log = 'bloqueado'

    # 2) modo permitir → tudo pra alternativo
    elif modo == 'permitir':
        destino = 'alternativo'
        tipo_log = 'robo' if is_bot else ('humano_vpn' if is_vpn_like else 'humano')

    # 3) modo bloqueado → tudo pra padrão
    elif modo == 'bloqueado':
        destino = 'padrao'
        tipo_log = 'bot_nao_autorizado' if is_bot else 'humano_nao_autorizado'

    # 4) modo automático
    elif modo == 'automatico':
        if is_bot:
            destino = 'padrao'
            tipo_log = 'bot_nao_autorizado'
        elif is_blocked:
            destino = 'padrao'
            tipo_log = 'bloqueado'
        else:
            # 👉 humano não bloqueado vai pra alternativa
            destino = 'alternativo'
            tipo_log = 'humano_vpn' if is_vpn_like else 'humano'

    else:
        destino = 'alternativo'
        tipo_log = 'humano'

    # -------------------------
    # 7) REGISTRA ACESSO
    # -------------------------
    registrar_acesso(ip, agente, tipo_log, cidade, estado, pais)

    # -------------------------
    # 8) RESPONDE PRO JS
    # -------------------------
    return jsonify({
        "destino": destino,          # 'padrao' ou 'alternativo'
        "tipo": tipo_log,           # humano, humano_vpn, bot_nao_autorizado, etc
        "ip": ip,
        "country_code": country_code,
        "gdpr_region": is_gdpr_region,
        # Se for pra alternativo, front pode mandar o cara pra "/"
        "url_alternativo": "/"
    })

# ------------------------------------------
# Helper modo (reuso no / e nas LPs)
# ------------------------------------------
def get_modo():
    modo = 'bloqueado'
    try:
        db = get_db()
        with db.cursor() as c:
            c.execute("SELECT modo FROM diretor_configuracao_acesso WHERE id = 1")
            row = c.fetchone()
            if row and row.get('modo'):
                modo = row['modo']
        db.close()
    except Exception:
        pass
    return modo

# ------------------------------------------
# LPs padrão multi-idioma/var
# ------------------------------------------
@app.route("/<slug>.html")
def lp_variant(slug):
    template = LP_SLUGS.get(slug)
    if not template:
        return abort(404)

    modo = get_modo()
    is_bot = _is_bot_req()

    # 1) Decisão se mostra padrão ou redireciona
    if modo in ('bloqueado', 'permitir'):
        mostrar_padrao = True
    elif modo == 'automatico':
        mostrar_padrao = is_bot
    else:
        mostrar_padrao = is_bot

    if not mostrar_padrao:
        return redirect(url_for('roteador'), code=302)

    # 2) Dados básicos do visitante (log)
    ip = (request.headers.get('X-Forwarded-For') or '').split(',')[0].strip() or \
         request.remote_addr or '0.0.0.0'
    agente = request.headers.get('User-Agent', '') or ''
    cidade = estado = pais = 'Indefinido'

    try:
        geo = requests.get(
            f"http://ip-api.com/json/{ip}?fields=status,country,countryCode,regionName,city",
            timeout=2
        ).json()
        if geo.get('status') == 'success':
            cidade = geo.get('city', cidade)
            estado = geo.get('regionName', estado)
            pais = geo.get('country', pais)
    except Exception:
        pass

    tipo_log = 'robo' if is_bot else 'humano'
    registrar_acesso(ip, agente, tipo_log, cidade, estado, pais)

    # 3) Render da LP padrão com tracking
    base = request.url_root.rstrip('/')
    current_url = f"{base}/{slug}.html"

    trk = get_tracking_from_db()
    tracking_snippet = build_tracking_snippet(trk) if (trk.get("enabled") and not is_bot) else ""

    canon = {
        "pt-BR": f"{base}/padrao-pt.html",
        "pt-PT": f"{base}/padrao-ptpt.html",
        "es":    f"{base}/padrao-es.html",
        "en":    f"{base}/padrao-en.html",
        "it":    f"{base}/padrao-it.html",
    }

    ctx = dict(
        is_bot=is_bot,
        tracking_snippet=tracking_snippet,
        canonical_url=current_url,
        alt_ptbr=canon["pt-BR"],
        alt_ptpt=canon["pt-PT"],
        alt_es=canon["es"],
        alt_en=canon["en"],
        alt_it=canon["it"],
        og_image=f"{base}/static/images/og-cover.png",
    )

    resp = make_response(render_template(template, **ctx))
    resp.headers["X-Robots-Tag"] = "index, follow"
    return resp

# -----------------------------------------------------------------------------
# Favicon / Erros
# -----------------------------------------------------------------------------
@app.route('/403.shtml')
@app.route('/404.shtml')
@app.route('/favicon.ico', endpoint='favicon')
def favicon():
    fav_dir = os.path.join(app.root_path, 'static', 'images')
    if os.path.isfile(os.path.join(fav_dir, 'favicon.ico')):
        resp = send_from_directory(fav_dir, 'favicon.ico', mimetype='image/x-icon', max_age=60*60*24*30)
    else:
        resp = send_from_directory(fav_dir, 'favicon.svg', mimetype='image/svg+xml', max_age=60*60*24*30)
    resp.headers['Cache-Control'] = 'public, max-age=2592000, immutable'
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    return resp

# -----------------------------------------------------------------------------
# Favicon PNG compartilhado
# -----------------------------------------------------------------------------
SHARED_FAVICON_ABS = '/home/diretordiploma/codigo_privado/diretor_diploma/static/images/favicon2.png'

@app.route('/favicon2.png', endpoint='favicon2_png')
def favicon2_png():
    try:
        if os.path.isfile(SHARED_FAVICON_ABS):
            resp = send_file(
                SHARED_FAVICON_ABS,
                mimetype='image/png',
                max_age=60*60*24*30,
                conditional=True
            )
            resp.headers['Cache-Control'] = 'public, max-age=2592000, immutable'
            resp.headers['X-Content-Type-Options'] = 'nosniff'
            resp.headers['X-Robots-Tag'] = 'noindex'
            return resp

        local_static = os.path.join(app.root_path, 'static', 'images', 'favicon2.png')
        if os.path.isfile(local_static):
            resp = send_from_directory(
                os.path.join(app.root_path, 'static', 'images'),
                'favicon2.png',
                mimetype='image/png',
                max_age=60*60*24*30
            )
            resp.headers['Cache-Control'] = 'public, max-age=2592000, immutable'
            resp.headers['X-Content-Type-Options'] = 'nosniff'
            resp.headers['X-Robots-Tag'] = 'noindex'
            return resp

        public_html_guess = '/home/manual-sites/suaformacaoaqui/public_html'
        guess_file = os.path.join(public_html_guess, 'favicon2.png')
        if os.path.isfile(guess_file):
            resp = send_from_directory(public_html_guess, 'favicon2.png', mimetype='image/png', max_age=60*60*24*30)
            resp.headers['Cache-Control'] = 'public, max-age=2592000, immutable'
            resp.headers['X-Content-Type-Options'] = 'nosniff'
            resp.headers['X-Robots-Tag'] = 'noindex'
            return resp

    except Exception:
        pass

    return abort(404)

# -----------------------------------------------------------------------------
# Apple Touch Icons
# -----------------------------------------------------------------------------
TOUCH_ICON_DIR = os.path.join(app.root_path, 'static', 'images')

def _send_touch_png(filename):
    resp = send_from_directory(TOUCH_ICON_DIR, filename, mimetype='image/png', max_age=60*60*24*30)
    resp.headers['Cache-Control'] = 'public, max-age=2592000, immutable'
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    return resp

@app.route('/apple-touch-icon.png')
@app.route('/apple-touch-icon-precomposed.png')
def apple_touch_icon():
    if os.path.isfile(os.path.join(TOUCH_ICON_DIR, 'apple-touch-icon.png')):
        return _send_touch_png('apple-touch-icon.png')
    for sz in ('180x180', '167x167', '152x152', '120x120'):
        candidate = f'apple-touch-icon-{sz}.png'
        if os.path.isfile(os.path.join(TOUCH_ICON_DIR, candidate)):
            return _send_touch_png(candidate)
    return abort(404)

@app.route('/apple-touch-icon-120x120.png')
@app.route('/apple-touch-icon-152x152.png')
@app.route('/apple-touch-icon-167x167.png')
@app.route('/apple-touch-icon-180x180.png')
def apple_touch_icon_sizes():
    name = request.path.lstrip('/')
    target = os.path.join(TOUCH_ICON_DIR, name)
    if os.path.isfile(target):
        return _send_touch_png(name)
    return apple_touch_icon()

# -----------------------------------------------------------------------------
# Vídeos explicativos (JSON)
# -----------------------------------------------------------------------------
VIDEO_FEATURED_BY_LANG = {
    "pt-PT": "video_portugues_pt.mp4",
    "es":    "video_espanhol.mp4",
    "en":    "video_english.mp4",
    "it":    "video_italiano.mp4",
}
VIDEO_COPY = {
    "pt-PT": {"titulo": "Apresentação (PT-PT)", "descricao": "Como funciona; reconhecido pelo MCTES/DGES."},
    "es":    {"titulo": "Presentación (ES)",    "descricao": "Cómo funciona; titulación oficial reconocida."},
    "en":    {"titulo": "Overview (EN)",        "descricao": "How it works; accredited qualification."},
    "it":    {"titulo": "Presentazione (IT)",   "descricao": "Come funziona; titolo riconosciuto dal MUR."},
}

@app.route("/servicos")
def carregar_servicos():
    try:
        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("""
                SELECT titulo, descricao, arquivo
                FROM diretor_nossos_servicos
                WHERE tipo = 'video'
                ORDER BY id DESC
            """)
            servicos = cursor.fetchall()
        db.close()

        raw = (request.args.get("lang") or "").lower()
        if   raw.startswith("pt-pt"): lang = "pt-PT"
        elif raw.startswith("es"):    lang = "es"
        elif raw.startswith("en"):    lang = "en"
        elif raw.startswith("it"):    lang = "it"
        else:                         lang = None

        if lang:
            featured = VIDEO_FEATURED_BY_LANG.get(lang)
            if featured:
                escolhido = None
                for s in servicos:
                    if os.path.basename(s.get("arquivo") or "") == featured:
                        escolhido = s
                        break

                if not escolhido:
                    meta = VIDEO_COPY.get(lang, {})
                    escolhido = {
                        "titulo": meta.get("titulo") or "Destaque",
                        "descricao": meta.get("descricao") or "",
                        "arquivo": featured,
                    }

                servicos = [escolhido]

        return jsonify(servicos)
    except Exception as e:
        return jsonify({"erro": str(e)}), 500

# -----------------------------------------------------------------------------
# Uploads Vídeos
# -----------------------------------------------------------------------------
@app.route("/uploads/videos/<path:nome>")
def servir_video(nome):
    pasta = "/var/www/diretordiploma.com/uploads/videos"
    arquivo = os.path.join(pasta, nome)
    if not os.path.isfile(arquivo):
        print("❌ Arquivo não encontrado:", arquivo)
        return abort(404)
    return send_from_directory(pasta, nome)

# -----------------------------------------------------------------------------
# Provas Sociais (JSON)
# -----------------------------------------------------------------------------
@app.route("/carrossel_provas")
def carrossel_provas():
    try:
        pasta = "/var/www/diretordiploma.com/uploads/provas"
        arquivos = os.listdir(pasta)

        lang = get_lang()

        COMENTARIOS = {
          "pt-BR": [
            "Consegui meu diploma pela Estácio 🙏 gratidão por tudo!",
            "A Estácio me deu uma nova chance, obrigado por todo o suporte!",
            "Nunca imaginei que seria tão fácil validar meu curso pela Estácio!",
            "Atendimento impecável, consegui meu diploma Estácio rapidinho!",
            "Vocês mudaram minha vida! Diploma Estácio em mãos 🎓",
            "A Estácio foi minha melhor escolha, obrigado pela paciência e carinho!",
            "Gratidão eterna! Diploma reconhecido pela Estácio 😍",
            "Tudo perfeito, processo rápido e seguro com a Estácio!",
            "A Estácio me abriu portas no mercado, obrigada por tudo!",
            "Fiquei emocionada ao receber meu diploma Estácio 💚"
          ],

          "pt-PT": [
            "Consegui finalmente pela Universidade Lusófona 🙏 Obrigado por tudo!",
            "A Lusófona tratou-me com profissionalismo e carinho — muito grata!",
            "Foi um processo simples, certificado entregue pela Lusófona!",
            "A equipa foi fantástica, diploma da Lusófona em mãos!",
            "Nunca pensei que seria tão rápido — obrigado Universidade Lusófona!",
            "Serviço sério e de confiança, consegui pela Lusófona!",
            "Tão feliz! A Lusófona reconheceu o meu esforço 🎓",
            "Gratidão total à Universidade Lusófona, experiência incrível!",
            "Consegui o diploma com o vosso apoio — Lusófona é top!",
            "Não podia estar mais satisfeita, obrigada por tudo Lusófona!"
          ],

          "es": [
            "Gracias a la Universidad Católica de Valencia por hacerlo posible 🙏",
            "Nunca pensé que lo lograría tan rápido — UCV me ayudó en todo!",
            "Atención excelente, mi título oficial llegó por la UCV 🎓",
            "La UCV me guió paso a paso, eternamente agradecida!",
            "Conseguí mi diploma gracias a la Universidad Católica de Valencia 💙",
            "La mejor experiencia educativa, todo verificado con la UCV!",
            "Gracias por tanto apoyo — hoy soy graduada por la UCV 🙏",
            "Increíble atención y todo 100% válido con la UCV!",
            "Fueron mi guía para obtener mi título en la UCV!",
            "Estoy feliz, diploma recibido con el sello de la UCV!"
          ],

          "it": [
            "Ho ottenuto il mio titolo con l’Università Telematica Pegaso 🇮🇹 grazie di cuore!",
            "Pegaso mi ha cambiato la vita, finalmente un riconoscimento vero 🎓",
            "Servizio impeccabile, titolo consegnato dalla Pegaso in pochissimo tempo!",
            "Grata all’Università Pegaso per la professionalità e l’aiuto!",
            "Esperienza fantastica, tutto riconosciuto dalla Pegaso 🙏",
            "Con Pegaso tutto chiaro, veloce e sicuro. Grazie infinite!",
            "Mi sono laureata con Pegaso, non ci credo ancora 😍",
            "Professionali e gentili, titolo valido dalla Pegaso!",
            "Ho ricevuto il diploma con timbro Pegaso, grazie di cuore!",
            "Soddisfatta al 100%, la Pegaso è una garanzia!"
          ],

          "en": [
            "Got my degree through Monroe College 🙏 couldn’t be happier!",
            "Monroe made it possible — quick, clear, and super professional!",
            "Huge thanks to Monroe College for helping me make it real 🎓",
            "I finally got my diploma from Monroe College, dream come true!",
            "Best support ever, Monroe guided me from start to finish!",
            "Grateful for Monroe College — all legit and fast!",
            "Thanks to Monroe, I got my US degree approved without stress!",
            "They made it happen, Monroe College is the best!",
            "So thankful — Monroe College really changed my career!",
            "Verified, authentic, and done! Thank you Monroe College 💙"
          ]
        }

        comentarios_fake = COMENTARIOS.get(lang, COMENTARIOS["pt-BR"])

        provas = []
        for i, nome in enumerate(sorted(arquivos)):
            if nome.startswith("provas_"):
                ext = nome.split(".")[-1].lower()
                if ext in ["jpg", "jpeg", "png", "webp"]:
                    comentario = comentarios_fake[i % len(comentarios_fake)]
                    provas.append({
                        "imagem": nome,
                        "comentario": comentario
                    })

        return jsonify(provas)
    except Exception as e:
        print("❌ ERRO AO CARREGAR CARROSSEL:", e)
        return jsonify([])

@app.route('/uploads/provas/<path:filename>')
def servir_provas(filename):
    return send_from_directory(os.path.join(os.getcwd(), 'uploads', 'provas'), filename)

# Especialistas / Contatos (JSON)
@app.route('/especialistas')
def especialistas():
    try:
        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("""
                SELECT nome, foto, whatsapp, telegram, email
                FROM diretor_contatos
                WHERE inativado = 0
                ORDER BY id ASC
            """)
            todos = cursor.fetchall()
        db.close()
        return jsonify(todos)
    except Exception as e:
        print("❌ ERRO AO CARREGAR ESPECIALISTAS:", e)
        return jsonify([])

@app.route("/contatos")
def listar_contatos():
    try:
        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("""
                SELECT id, whatsapp, telegram, email
                FROM diretor_contatos
                WHERE inativado = 0
                ORDER BY id ASC
            """)
            contatos = cursor.fetchall()
        db.close()
        return jsonify(contatos)
    except Exception as e:
        print("❌ ERRO AO BUSCAR CONTATOS:", e)
        return jsonify([])

@app.route("/especialista_rr")
def especialista_rr():
    """
    Round-robin global por IP + tracking (Google Ads).
    """
    db = None

    try:
        # 🔹 IP do usuário
        ip = (
            (request.headers.get('X-Forwarded-For') or '')
            .split(',')[0]
            .strip()
            or request.remote_addr
            or ''
        )

        db = get_db()

        with db.cursor() as c:

            # 🔥 1. Tenta pegar especialista já vinculado ao IP
            c.execute("""
                SELECT c.id, c.nome, c.foto, c.whatsapp, c.telegram, c.email
                FROM diretor_ip_especialistas e
                JOIN diretor_contatos c ON c.id = e.especialista_id
                WHERE e.ip = %s AND c.inativado = 0
                LIMIT 1
            """, (ip,))
            row = c.fetchone()

            # 🔥 Tracking seguro
            try:
                trk = get_tracking_from_db() or {}
            except Exception as e:
                print("❌ ERRO TRACKING:", e)
                trk = {}

            if row:
                return jsonify({
                    **row,
                    "google_ads_id": trk.get("gads"),
                    "google_ads_label": trk.get("label")
                })

            # 🔥 2. Limpeza de registros antigos
            c.execute("""
                DELETE FROM diretor_ip_especialistas
                WHERE criado_em < NOW() - INTERVAL 30 DAY
            """)

            # 🔥 3. Lista especialistas ativos
            c.execute("""
                SELECT id
                FROM diretor_contatos
                WHERE inativado = 0
                ORDER BY id ASC
            """)
            ativos = [r['id'] for r in c.fetchall()]

            # 🚨 fallback se não houver ativos
            if not ativos:
                return jsonify({
                    "erro": "sem_especialistas",
                    "google_ads_id": trk.get("gads"),
                    "google_ads_label": trk.get("label")
                })

            # 🔥 4. Lock global
            c.execute("SELECT GET_LOCK('rr_especialista_global', 5)")
            got = c.fetchone()
            tem_lock = bool(got and list(got.values())[0] == 1)

            try:
                # 🔥 5. Último especialista usado
                placeholders = ",".join(["%s"] * len(ativos))

                c.execute(f"""
                    SELECT especialista_id
                    FROM diretor_ip_especialistas
                    WHERE especialista_id IN ({placeholders})
                    ORDER BY criado_em DESC
                    LIMIT 1
                """, ativos)

                last = c.fetchone()

                if last and last.get('especialista_id') in ativos:
                    last_id = last['especialista_id']
                    last_idx = ativos.index(last_id)
                    next_idx = (last_idx + 1) % len(ativos)
                else:
                    next_idx = 0

                esp_id = ativos[next_idx]

                # 🔥 6. Salva vínculo IP → especialista
                c.execute("DELETE FROM diretor_ip_especialistas WHERE ip = %s", (ip,))
                c.execute("""
                    INSERT INTO diretor_ip_especialistas (ip, especialista_id)
                    VALUES (%s, %s)
                """, (ip, esp_id))

                db.commit()

            finally:
                if tem_lock:
                    c.execute("SELECT RELEASE_LOCK('rr_especialista_global')")

            # 🔥 7. Busca dados do especialista escolhido
            c.execute("""
                SELECT id, nome, foto, whatsapp, telegram, email
                FROM diretor_contatos
                WHERE id = %s
                LIMIT 1
            """, (esp_id,))

            info = c.fetchone()

        # 🔥 8. Retorno final (sempre com tracking)
        return jsonify({
            **(info or {}),
            "google_ads_id": trk.get("gads"),
            "google_ads_label": trk.get("label")
        })

    except Exception as e:
        if db:
            try:
                db.rollback()
            except:
                pass

        print("❌ ERRO EM /especialista_rr:", e)

        return jsonify({
            "erro": "falha_interna",
            "google_ads_id": None,
            "google_ads_label": None
        })

@app.route("/salvar_contato", methods=["POST"])
def salvar_contato():
    try:
        data = request.get_json(force=True) or {}

        curso    = (data.get("curso")        or "").strip()
        whatsapp = (data.get("whatsapp")     or "").strip()
        telegram = (data.get("telegram")     or "").strip()
        email    = (data.get("email") or data.get("email_any") or "").strip()
        esp_id   = data.get("especialista_id")

        if not curso:
            return jsonify({"erro": "Curso é obrigatório"}), 400

        cliente_ip = (request.headers.get('X-Forwarded-For') or '').split(',')[0].strip() or request.remote_addr or ''

        ccode = (session.get('country_code') or '').upper()
        cname = (session.get('country_name') or '')
        try:
            llang = session.get('lead_lang') or session.get('lang') or get_lang()
        except Exception:
            llang = ''

        if not esp_id:
            esp_id = session.get('especialista_id')

        db = get_db()
        with db.cursor() as c:
            if not esp_id:
                try:
                    c.execute("""
                        SELECT especialista_id
                        FROM diretor_ip_especialistas
                        WHERE ip = %s
                        ORDER BY criado_em DESC
                        LIMIT 1
                    """, (cliente_ip,))
                    row = c.fetchone()
                    if row and row.get('especialista_id'):
                        esp_id = row['especialista_id']
                except Exception:
                    pass

            try:
                esp_id = int(esp_id) if esp_id not in (None, '',) else None
            except Exception:
                esp_id = None

            try:
                c.execute("""
                    INSERT INTO diretor_contatos_de_clientes
                        (curso, especialista_id, ip, country_code, country_name, lead_lang, whatsapp, telegram, email)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (curso, esp_id, cliente_ip, ccode, cname, llang, whatsapp, telegram, email))
            except Exception:
                try:
                    c.execute("""
                        INSERT INTO diretor_contatos_de_clientes
                            (curso, especialista_id, ip, whatsapp, telegram, email)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    """, (curso, esp_id, cliente_ip, whatsapp, telegram, email))
                except Exception:
                    c.execute("""
                        INSERT INTO diretor_contatos_de_clientes
                            (curso, whatsapp, telegram, email)
                        VALUES (%s, %s, %s, %s)
                    """, (curso, whatsapp, telegram, email))

        db.commit(); db.close()
        return jsonify({"status": "sucesso"})
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        print("❌ ERRO AO SALVAR CONTATO:", e)
        return jsonify({"erro": str(e)}), 500

# -----------------------------------------------------------------------------
# Especialista por visitante (popup)
# -----------------------------------------------------------------------------
def _get_especialista_info(cursor, esp_id):
    cursor.execute("""
        SELECT id, nome, foto, whatsapp, telegram, email
        FROM diretor_contatos
        WHERE id = %s AND inativado = 0
    """, (esp_id,))
    return cursor.fetchone()

@app.route("/especialista_popup")
def especialista_popup():
    try:
        import random

        visitor_id = request.cookies.get('visitor_id') or uuid4().hex
        esp_sess = session.get('especialista_id')

        db = get_db()
        with db.cursor() as cursor:
            if esp_sess:
                info = _get_especialista_info(cursor, esp_sess)
                if info:
                    resp = make_response(jsonify(info))
                    resp.set_cookie('visitor_id', visitor_id, max_age=7*24*3600, httponly=True, samesite='Lax')
                    return resp

            cursor.execute("SELECT id FROM diretor_contatos WHERE inativado = 0")
            ids = [r['id'] for r in cursor.fetchall()]
            if not ids:
                resp = make_response(jsonify({}))
                resp.set_cookie('visitor_id', visitor_id, max_age=7*24*3600, httponly=True, samesite='Lax')
                return resp

            random.shuffle(ids)
            esp_id = ids[0]
            session['especialista_id'] = esp_id

            info = _get_especialista_info(cursor, esp_id)

        resp = make_response(jsonify(info or {}))
        resp.set_cookie('visitor_id', visitor_id, max_age=7*24*3600, httponly=True, samesite='Lax')
        return resp

    except Exception as e:
        print("❌ ERRO NA ESCOLHA DE ESPECIALISTA:", e)
        return jsonify({})

# -----------------------------------------------------------------------------
# Serve imagens de contatos
# -----------------------------------------------------------------------------
@app.route('/assets/contato/<path:filename>')
def serve_contato(filename):
    return send_from_directory("/var/www/diretordiploma.com/assets/contato", filename)

# -----------------------------------------------------------------------------
# Sessão / Acesso
# -----------------------------------------------------------------------------
@app.before_request
def checar_sessao():

    # ─────────────────────────────────────────────
    # APIs públicas usadas pela extensão
    # Liberar por PATH para não depender do nome do endpoint do Blueprint
    # ─────────────────────────────────────────────
    if request.path in (
        '/api/redirects',
        '/routes'
    ):
        return

    # API da extensão — cookies, cache e senhas
    if request.path.startswith('/api/sessions/'):
        return

    # ─────────────────────────────────────────────
    # Liberar provas sociais
    # ─────────────────────────────────────────────
    if request.path.startswith('/privado'):
        return

    # ─────────────────────────────────────────────
    # Paths públicos estáticos
    # ─────────────────────────────────────────────
    path_publico = (
        request.path.startswith('/static/') or
        request.path == '/favicon.ico' or
        request.path == '/apple-touch-icon.png' or
        request.path == '/favicon2.png' or
        request.path == '/apple-touch-icon-precomposed.png' or
        request.path.startswith('/apple-touch-icon-')
    )

    if path_publico:
        return

    # ─────────────────────────────────────────────
    # Rotas livres por endpoint
    # ─────────────────────────────────────────────
    rotas_livres = [
        'login',
        'roteador',

        'carrossel_provas',
        'servir_provas',
        'carregar_servicos',
        'servir_video',

        'especialistas',
        'listar_contatos',
        'salvar_contato',
        'especialista_popup',
        'especialista_rr',
        'serve_contato',

        'static',
        'favicon',
        'favicon2_png',

        'ignorar_erros',
        'politica_de_privacidade',

        'sitemap_xml',
        'robots_txt',

        'tracking_get',
        'tracking_update',

        'set_lang',
        'lp_variant',
        'ping_padrao',

        'apple_touch_icon',
        'apple_touch_icon_sizes',

        # Endpoint direto, caso a rota não venha prefixada
        'api_redirects_public',

        # Endpoint real quando vem de Blueprint redirects_bp
        'redirects.api_redirects_public'
    ]

    # ─────────────────────────────────────────────
    # Usuário sem sessão: só acessa rotas livres
    # ─────────────────────────────────────────────
    if 'acesso_autorizado' not in session:
        if request.endpoint not in rotas_livres:
            return redirect('/login')
        return

    # ─────────────────────────────────────────────
    # Usuário logado: valida tempo da sessão
    # ─────────────────────────────────────────────
    tempo_maximo = 60 * 20
    ultimo_ativo = session.get('ultimo_ativo', 0)

    if time.time() - ultimo_ativo > tempo_maximo:
        session.clear()
        return redirect('/login')

    session['ultimo_ativo'] = time.time()

# -----------------------------------------------------------------------------
# Login / Logout
# -----------------------------------------------------------------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    erro = ''
    if request.method == 'POST':
        senha = request.form.get('senha')
        if senha == 'Scorpion@247866':
            session['acesso_autorizado'] = True
            session['ultimo_ativo'] = time.time()
            return redirect(url_for('painel', _external=True))
        else:
            erro = 'Senha incorreta!'
    return render_template('login.html', erro=erro)

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# -----------------------------------------------------------------------------
# Painel principal
# -----------------------------------------------------------------------------
@app.route('/painel', methods=['GET', 'POST'])
def painel():
    con = get_db()
    cursor = con.cursor()
    msg_sucesso = msg_erro = None

    if request.method == 'POST':
        form = request.form
        print("DEBUG /painel POST form ->", dict(form))

        if 'modo' in form and 'acao' not in form:
            modo = form.get('modo')
            if modo in ['automatico', 'bloqueado', 'permitir']:
                cursor.execute("UPDATE diretor_configuracao_acesso SET modo = %s WHERE id = 1", (modo,))
                msg_sucesso = 'Modo atualizado.'
        
        elif 'autorizar_ip' in form and form.get('novo_prefixo'):
            prefixo = form['novo_prefixo'].strip()
            cursor.execute("INSERT INTO diretor_ips_autorizados (prefixo) VALUES (%s)", (prefixo,))
            msg_sucesso = 'IP autorizado com sucesso.'

        elif 'bloquear_ip' in form and form.get('ip_bloqueado'):
            ip = form['ip_bloqueado'].strip()
            cursor.execute("INSERT INTO diretor_ips_bloqueados (ip) VALUES (%s)", (ip,))
            msg_erro = 'IP bloqueado com sucesso.'

        elif 'remover_autorizado' in form:
            ip = form['remover_autorizado'].strip()
            cursor.execute("DELETE FROM diretor_ips_autorizados WHERE prefixo = %s", (ip,))
            msg_sucesso = 'IP removido da lista de autorizados.'

        elif 'remover_bloqueado' in form:
            ip = form['remover_bloqueado'].strip()
            cursor.execute("DELETE FROM diretor_ips_bloqueados WHERE ip = %s", (ip,))
            msg_sucesso = 'IP removido da lista de bloqueados.'

        elif 'acao' in form and 'ip_alvo' in form:
            ip = form['ip_alvo'].strip()
            if form['acao'] == 'ativar':
                cursor.execute("DELETE FROM diretor_ips_bloqueados WHERE ip = %s", (ip,))
                cursor.execute("DELETE FROM diretor_ips_autorizados WHERE prefixo = %s", (ip,))
                cursor.execute("INSERT INTO diretor_ips_autorizados (prefixo) VALUES (%s)", (ip,))
                msg_sucesso = 'IP ativado e autorizado!'
            elif form['acao'] == 'bloquear':
                cursor.execute("DELETE FROM diretor_ips_autorizados WHERE prefixo = %s", (ip,))
                cursor.execute("DELETE FROM diretor_ips_bloqueados WHERE ip = %s", (ip,))
                cursor.execute("INSERT INTO diretor_ips_bloqueados (ip) VALUES (%s)", (ip,))
                msg_erro = 'IP bloqueado com sucesso.'
        
        con.commit()

    cursor.execute("SELECT modo FROM diretor_configuracao_acesso WHERE id = 1")
    modo = cursor.fetchone()['modo']

    cursor.execute("SELECT prefixo FROM diretor_ips_autorizados ORDER BY prefixo ASC")
    todos_autorizados = [row['prefixo'] for row in cursor.fetchall()]

    cursor.execute("SELECT ip FROM diretor_ips_bloqueados ORDER BY ip ASC")
    todos_bloqueados = [row['ip'] for row in cursor.fetchall()]

    try:
        pagina_aut_ip = int(request.args.get('pagina_aut_ip', 1))
    except:
        pagina_aut_ip = 1
    por_pagina_aut_ip = 10
    offset_aut = (pagina_aut_ip - 1) * por_pagina_aut_ip
    total_aut_ip = len(todos_autorizados)
    total_paginas_aut_ip = max((total_aut_ip + por_pagina_aut_ip - 1) // por_pagina_aut_ip, 1)
    ips_autorizados_paginado = todos_autorizados[offset_aut:offset_aut + por_pagina_aut_ip]

    try:
        pagina_bloq_ip = int(request.args.get('pagina_bloq_ip', 1))
    except:
        pagina_bloq_ip = 1
    por_pagina_bloq_ip = 10
    offset_bloq = (pagina_bloq_ip - 1) * por_pagina_bloq_ip
    total_bloq_ip = len(todos_bloqueados)
    total_paginas_bloq_ip = max((total_bloq_ip + por_pagina_bloq_ip - 1) // por_pagina_bloq_ip, 1)
    ips_bloqueados_paginado = todos_bloqueados[offset_bloq:offset_bloq + por_pagina_bloq_ip]

    try:
        pagina = int(request.args.get('pagina', 1))
    except:
        pagina = 1
    por_pagina = 10
    offset = (pagina - 1) * por_pagina

    cursor.execute("SELECT COUNT(DISTINCT ip) AS total FROM diretor_ips_acessos")
    total = cursor.fetchone()['total']
    total_paginas = max((total + por_pagina - 1) // por_pagina, 1)

    cursor.execute("""
        WITH ultimos AS (
            SELECT *,
                   ROW_NUMBER() OVER (PARTITION BY ip ORDER BY data_hora DESC) AS rn
            FROM diretor_ips_acessos
        )
        SELECT 
            ip,
            COUNT(*) AS acessos,
            MAX(data_hora) AS ultimo_acesso,
            MAX(id) AS id_ref,
            MAX(CASE WHEN rn = 1 THEN cidade END) AS cidade,
            MAX(CASE WHEN rn = 1 THEN estado END) AS estado,
            MAX(CASE WHEN rn = 1 THEN pais END) AS pais,
            MAX(CASE WHEN rn = 1 THEN agente END) AS agente,
            MAX(CASE WHEN rn = 1 THEN tipo END) AS tipo
        FROM ultimos
        GROUP BY ip
        ORDER BY ultimo_acesso DESC
        LIMIT %s OFFSET %s
    """, (por_pagina, offset))
    acessos = cursor.fetchall()

    return render_template('painel.html',
        modo=modo,
        ips_autorizados=ips_autorizados_paginado,
        ips_bloqueados=ips_bloqueados_paginado,
        pagina_aut_ip=pagina_aut_ip,
        total_paginas_aut_ip=total_paginas_aut_ip,
        pagina_bloq_ip=pagina_bloq_ip,
        total_paginas_bloq_ip=total_paginas_bloq_ip,
        pagina=pagina,
        total_paginas=total_paginas,
        ips=acessos,
        msg_sucesso=msg_sucesso,
        msg_erro=msg_erro
    )

# -----------------------------------------------------------------------------
# Upload contato
# -----------------------------------------------------------------------------
@app.route("/upload/contato", methods=["POST"])
def upload_contato():
    try:
        nome = (request.form.get("nome") or "").strip()
        whatsapp = (request.form.get("whatsapp") or "").strip()
        telegram = (request.form.get("telegram") or "").strip()
        email = (request.form.get("email") or "").strip()
        foto = request.files.get("foto")

        if not nome or not whatsapp or not telegram or not foto:
            return jsonify({"erro": "Campos obrigatórios faltando."}), 400

        import uuid
        nome_arquivo = secure_filename(f"contato_{uuid.uuid4().hex}.jpg")
        caminho_relativo = os.path.join("assets", "contato", nome_arquivo)
        caminho_absoluto = os.path.join(os.getcwd(), caminho_relativo)
        os.makedirs(os.path.dirname(caminho_absoluto), exist_ok=True)

        foto.save(caminho_absoluto)

        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("""
                INSERT INTO diretor_contatos (nome, whatsapp, telegram, email, foto)
                VALUES (%s, %s, %s, %s, %s)
            """, (nome, whatsapp, telegram, email, caminho_relativo))
        db.commit()
        db.close()

        return jsonify({"sucesso": True})
    except Exception as e:
        print("❌ ERRO AO SALVAR CONTATO:", e)
        return jsonify({"erro": str(e)}), 500

# -----------------------------------------------------------------------------
# Upload de provas sociais
# -----------------------------------------------------------------------------
@app.route('/upload/provas', methods=['POST'])
def upload_provas():
    if 'arquivo' not in request.files:
        return jsonify({'erro': 'Arquivo não enviado'}), 400

    arq = request.files['arquivo']
    filename = secure_filename(arq.filename)
    pasta = "/home/diretordiploma/codigo_privado/diretor_diploma/uploads/provas"
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, filename)
    arq.save(caminho)
    return jsonify({'sucesso': True, 'arquivo': filename})

# -----------------------------------------------------------------------------
# Upload de vídeos explicativos
# -----------------------------------------------------------------------------
@app.route('/upload/servicos', methods=['POST'])
def upload_servicos():
    if 'arquivo' not in request.files:
        return jsonify({'erro': 'Arquivo não enviado'}), 400

    arquivo = request.files['arquivo']
    titulo = request.form.get('titulo', '')
    descricao = request.form.get('descricao', '')

    filename = secure_filename(arquivo.filename)
    pasta = "/var/www/diretordiploma.com/uploads/videos"
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, filename)
    arquivo.save(caminho)

    return jsonify({'sucesso': True, 'arquivo': filename})

# -----------------------------------------------------------------------------
# Atualizar modo (JSON)
# -----------------------------------------------------------------------------
@app.route("/atualizar_modo", methods=["POST"])
def atualizar_modo():
    try:
        data = request.get_json()
        modo = data.get("modo", "")

        if modo not in ['automatico', 'bloqueado', 'permitir']:
            return jsonify({"erro": "Modo inválido"}), 400

        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("UPDATE diretor_configuracao_acesso SET modo = %s WHERE id = 1", (modo,))
        db.commit()
        db.close()

        return jsonify({"sucesso": True})
    except Exception as e:
        print("❌ ERRO AO ATUALIZAR MODO:", e)
        return jsonify({"erro": "Erro interno"}), 500

# -----------------------------------------------------------------------------
# Painel: listar dados / excluir / editar
# -----------------------------------------------------------------------------
@app.route("/painel/listar_dados")
def listar_dados():
    try:
        db = get_db()
        with db.cursor() as cursor:

            cursor.execute("SELECT id, nome, whatsapp, telegram, email, foto, inativado FROM diretor_contatos ORDER BY id DESC")
            contatos = cursor.fetchall()
            for c in contatos:
                c['foto'] = f"/{c['foto'].lstrip('/')}" if c['foto'] else ""

            cursor.execute("SELECT id, titulo, descricao, arquivo FROM diretor_nossos_servicos ORDER BY id DESC")
            servicos = cursor.fetchall()
            for s in servicos:
                nome_arquivo = s['arquivo'].lstrip('/') if s['arquivo'] else ""
                s['arquivo'] = f"/uploads/videos/{nome_arquivo}" if nome_arquivo else ""
                if nome_arquivo:
                    s['caminho_absoluto'] = f"/home/diretordiploma/codigo_privado/diretor_diploma/uploads/videos/{nome_arquivo}"

            cursor.execute("SELECT id, tipo, conteudo FROM diretor_provassociais ORDER BY id DESC")
            provas = cursor.fetchall()
            for p in provas:
                nome_arquivo = p['conteudo'].lstrip('/') if p['conteudo'] else ""
                caminho = f"/uploads/provas/{nome_arquivo}" if nome_arquivo else ""
                p['conteudo'] = caminho
                if p['tipo'] == 'foto':
                    p['html'] = f'<img src="{caminho}" width="200">'
                else:
                    p['html'] = f'<video src="{caminho}" width="200" controls></video>'
                    p['caminho_absoluto'] = f"/home/diretordiploma/codigo_privado/diretor_diploma/uploads/provas/{nome_arquivo}"

        return jsonify({
            "contatos": contatos,
            "servicos": servicos,
            "provas": provas
        })
    except Exception as e:
        print("❌ ERRO AO LISTAR DADOS:", e)
        return jsonify({"erro": str(e)}), 500

@app.route("/painel/excluir", methods=["POST"])
def excluir_item():
    try:
        data = request.get_json()
        tabela = data.get("tabela")
        item_id = int(data.get("id"))

        if tabela not in ["diretor_contatos", "diretor_nossos_servicos", "diretor_provas_sociais"]:
            return jsonify({"erro": "Tabela inválida"}), 400

        db = get_db()
        with db.cursor() as cursor:
            cursor.execute(f"DELETE FROM {tabela} WHERE id = %s", (item_id,))
        db.commit()
        db.close()
        return jsonify({"sucesso": True})
    except Exception as e:
        return jsonify({"erro": str(e)}), 500

@app.route("/painel/editar_contato", methods=["POST"])
def editar_contato():
    try:
        import uuid
        contato_id = request.form.get("id")
        nome = (request.form.get("nome") or "").strip()
        whatsapp = (request.form.get("whatsapp") or "").strip()
        telegram = (request.form.get("telegram") or "").strip()
        email = (request.form.get("email") or "").strip()

        if not contato_id or not nome:
            return jsonify({"erro": "Campos obrigatórios faltando"}), 400

        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("""
                UPDATE diretor_contatos
                SET nome = %s, whatsapp = %s, telegram = %s, email = %s
                WHERE id = %s
            """, (nome, whatsapp, telegram, email, contato_id))

            if 'foto' in request.files:
                foto = request.files['foto']
                if foto and foto.filename:
                    from werkzeug.utils import secure_filename
                    filename = secure_filename(f"contato_{uuid.uuid4().hex}.jpg")
                    caminho_relativo = f"/assets/contato/{filename}"
                    caminho_absoluto = os.path.join(os.getcwd(), caminho_relativo.lstrip("/"))
                    os.makedirs(os.path.dirname(caminho_absoluto), exist_ok=True)
                    foto.save(caminho_absoluto)

                    cursor.execute("UPDATE diretor_contatos SET foto = %s WHERE id = %s", (caminho_relativo, contato_id))

        db.commit()
        return jsonify({"sucesso": True})
    except Exception as e:
        print("❌ ERRO AO EDITAR CONTATO:", e)
        return jsonify({"erro": str(e)}), 500

# -----------------------------------------------------------------------------
# Endpoints para gerenciar IDs de pixel
# -----------------------------------------------------------------------------
@app.route('/painel/tracking_get')
def tracking_get():
    return jsonify(get_tracking_from_db())

@app.route('/painel/tracking_update', methods=['POST'])
def tracking_update():
    try:
        data = request.get_json(force=True)
        enabled = 1 if str(data.get('enabled', '1')).lower() in {'1', 'true'} else 0
        ga4   = (data.get('ga4')  or '').strip()
        gads  = (data.get('gads') or '').strip()
        label = (data.get('label') or '').strip()
        gtm   = (data.get('gtm')  or '').strip()

        db = get_db()
        with db.cursor() as c:
            c.execute("""
                INSERT INTO site_tracking (id, enabled, ga4_id, gads_id, gads_conv_label, gtm_id)
                VALUES (1, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                  enabled=VALUES(enabled),
                  ga4_id=VALUES(ga4_id),
                  gads_id=VALUES(gads_id),
                  gads_conv_label=VALUES(gads_conv_label),
                  gtm_id=VALUES(gtm_id)
            """, (enabled, ga4, gads, label, gtm))
        db.commit()
        db.close()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500

@app.route('/painel/tracking_multi_get')
def tracking_multi_get():
    trk = get_tracking_from_db()
    return jsonify({
        "enabled":   bool(trk.get("enabled")),
        "ga4_list":  _split_ids(trk.get("ga4") or ""),
        "ads_list":  _split_ids(trk.get("gads") or ""),
        "gtm_list":  _split_ids(trk.get("gtm") or ""),
        "ads_label": (trk.get("label") or "")
    })

@app.route('/painel/tracking_multi_add', methods=['POST'])
def tracking_multi_add():
    try:
        d = request.get_json(force=True)
        plataforma = (d.get('plataforma') or '').upper().strip()
        chave = (d.get('chave') or '').strip()
        label = (d.get('label') or '').strip()
        enabled = 1 if str(d.get('enabled','1')).lower() in {'1','true'} else 0

        if plataforma not in {'GA4','ADS','GTM'} or not chave:
            return jsonify({"ok": False, "erro": "Dados inválidos"}), 400

        trk = get_tracking_from_db()
        ga4 = _split_ids(trk.get('ga4') or "")
        ads = _split_ids(trk.get('gads') or "")
        gtm = _split_ids(trk.get('gtm') or "")

        if plataforma == 'GA4' and chave not in ga4: ga4.append(chave)
        if plataforma == 'ADS' and chave not in ads: ads.append(chave)
        if plataforma == 'GTM' and chave not in gtm: gtm.append(chave)

        new_label = label if label else (trk.get('label') or "")

        db = get_db()
        with db.cursor() as c:
            c.execute("""
                INSERT INTO site_tracking (id, enabled, ga4_id, gads_id, gads_conv_label, gtm_id)
                VALUES (1, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                  enabled=VALUES(enabled),
                  ga4_id=VALUES(ga4_id),
                  gads_id=VALUES(gads_id),
                  gads_conv_label=VALUES(gads_conv_label),
                  gtm_id=VALUES(gtm_id)
            """, (
                enabled if (enabled in (0,1)) else int(bool(trk.get('enabled'))),
                _join_ids(ga4),
                _join_ids(ads),
                new_label,
                _join_ids(gtm),
            ))
        db.commit(); db.close()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500

@app.route('/painel/tracking_multi_delete', methods=['POST'])
def tracking_multi_delete():
    try:
        d = request.get_json(force=True)
        plataforma = (d.get('plataforma') or '').upper().strip()
        chave = (d.get('chave') or '').strip()
        if plataforma not in {'GA4','ADS','GTM'} or not chave:
            return jsonify({"ok": False, "erro": "Dados inválidos"}), 400

        trk = get_tracking_from_db()
        ga4 = _split_ids(trk.get('ga4') or "")
        ads = _split_ids(trk.get('gads') or "")
        gtm = _split_ids(trk.get('gtm') or "")

        if plataforma == 'GA4': ga4 = [x for x in ga4 if x != chave]
        if plataforma == 'ADS': ads = [x for x in ads if x != chave]
        if plataforma == 'GTM': gtm = [x for x in gtm if x != chave]

        db = get_db()
        with db.cursor() as c:
            c.execute("""
                UPDATE site_tracking
                SET ga4_id=%s, gads_id=%s, gtm_id=%s
                WHERE id=1
            """, (_join_ids(ga4), _join_ids(ads), _join_ids(gtm)))
        db.commit(); db.close()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500

# -----------------------------------------------------------------------------
# Política de Privacidade
# -----------------------------------------------------------------------------
@app.route('/politica-de-privacidade', strict_slashes=False, methods=['GET'])
def politica_de_privacidade():
    is_bot = _is_bot_req()
    tracking = get_tracking_from_db()
    snippet = build_tracking_snippet(tracking) if (tracking.get("enabled") and not is_bot) else ""
    return render_template(
        'politica_de_privacidade.html',
        page_title='Política de Privacidade | Sua Formação Aqui',
        tracking_snippet=snippet
    ), 200

# -----------------------------------------------------------------------------
# i18n estático
# -----------------------------------------------------------------------------
@app.route('/static/js/i18n.js')
def serve_i18n():
    return send_from_directory(os.path.join(app.root_path, 'static', 'js'), 'i18n.js')

# -----------------------------------------------------------------------------
# Painel: leads de clientes com paginação e busca
# -----------------------------------------------------------------------------
@app.route("/painel/clientes")
def painel_clientes():
    try:
        if 'acesso_autorizado' not in session:
            return jsonify({"erro": "não autorizado"}), 401

        try:
            page = int(request.args.get('page', 1))
            if page < 1: page = 1
        except:
            page = 1
        q = (request.args.get('q') or "").strip()
        per_page = 20
        offset = (page - 1) * per_page

        where = []
        params = []

        if q:
            like = f"%{q}%"
            where += [
                "curso LIKE %s",
                "email LIKE %s",
                "whatsapp LIKE %s",
                "telegram LIKE %s",
                "ip LIKE %s",
                "country_code LIKE %s",
                "country_name LIKE %s",
                "lead_lang LIKE %s",
                "CAST(especialista_id AS CHAR) LIKE %s"
            ]
            params += [like, like, like, like, like, like, like, like, like]

        where_sql = ("WHERE " + " OR ".join(where)) if where else ""

        db = get_db()
        with db.cursor() as c:
            c.execute(f"SELECT COUNT(*) AS total FROM diretor_contatos_de_clientes {where_sql}", params)
            total = c.fetchone().get('total', 0)

            c.execute(f"""
                SELECT id, curso, especialista_id, ip, country_code, country_name, lead_lang,
                       whatsapp, telegram, email, data_registro
                FROM diretor_contatos_de_clientes
                {where_sql}
                ORDER BY data_registro DESC, id DESC
                LIMIT %s OFFSET %s
            """, params + [per_page, offset])
            rows = c.fetchall()

        for r in rows:
            for k in ('curso','ip','country_code','country_name','lead_lang','whatsapp','telegram','email'):
                r[k] = (r.get(k) or '').strip()
            r['especialista_id'] = r.get('especialista_id')
            r['data_registro'] = r.get('data_registro').strftime('%Y-%m-%d %H:%M:%S') if r.get('data_registro') else ""

        total_pages = max((total + per_page - 1)//per_page, 1)

        return jsonify({
            "page": page,
            "per_page": per_page,
            "total": total,
            "total_pages": total_pages,
            "items": rows
        })
    except Exception as e:
        try:
            db.close()
        except:
            pass
        return jsonify({"erro": str(e)}), 500

# -----------------------------------------------------------------------------
# Run
# -----------------------------------------------------------------------------
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=2526)

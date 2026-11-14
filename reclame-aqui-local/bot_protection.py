"""Proteção agressiva contra bots.

Roda antes de cada requisição e, quando identifica um acesso automatizado,
serve uma página de bloqueio com status 200 (sem redirecionamento HTTP),
para qualquer tipo de bot.

Sinais usados para detecção:
  1. User-Agent de bot conhecido (crawlers, scrapers, bibliotecas HTTP, scanners).
  2. User-Agent ausente ou muito curto.
  3. Ausência do cabeçalho Accept (navegadores sempre enviam).
  4. Honeypot: campo oculto no formulário que humanos não preenchem.
  5. Rate limit por IP (excesso de requisições em uma janela curta).

ATENÇÃO: esta proteção é agressiva. Ela também bloqueia bots legítimos,
como o Googlebot (indexação em buscadores) e prévias de link de redes
sociais e mensageiros. Em ambiente local de teste isso não importa; se um
dia o site for público e precisar de SEO, revise as listas abaixo.

Para desativar, comente a chamada de init_bot_protection(app) no app.py.
"""
import re
import time
from collections import defaultdict, deque

from flask import request, Response

# Nome do campo honeypot presente (oculto) nos formulários.
HONEYPOT_FIELD = "website"

# Janela e limite do rate limit (requisições de página por IP).
_RATE_WINDOW = 10      # segundos
_RATE_MAX = 40         # requisições na janela

# Padrões de User-Agent considerados bot (busca sem diferenciar maiúsculas).
_BOT_UA_PATTERNS = re.compile(
    r"bot|crawl|spider|scrape|slurp|curl|wget|python-requests|python-urllib|"
    r"aiohttp|httpx|go-http-client|java/|jakarta|okhttp|libwww|lwp-|perl|ruby|"
    r"scrapy|headless|phantomjs|selenium|puppeteer|playwright|node-fetch|axios|"
    r"postman|insomnia|httpclient|apache-http|mechanize|winhttp|python/|"
    r"facebookexternalhit|facebot|whatsapp|telegram|discord|slackbot|twitterbot|"
    r"linkedinbot|embedly|pinterest|redditbot|"
    r"semrush|ahrefs|mj12bot|dotbot|petalbot|bytespider|gptbot|chatgpt|ccbot|"
    r"claudebot|anthropic|perplexity|amazonbot|applebot|bingbot|googlebot|"
    r"adsbot|mediapartners|yandex|baidu|duckduck|sogou|exabot|seznambot|"
    # Bots de anúncios, verificação de ads e marketing:
    r"adidxbot|adbeat|adsbot-google|adwords|doubleverify|dv-crawler|moatbot|"
    r"integralads|iasbot|comscore|proximic|criteo|taboola|outbrain|grapeshot|"
    r"admantx|pagepeeker|addthis|adstxt|adscanner|adsense|adform|pubmatic|"
    r"appnexus|rubiconproject|openx|smartadserver|mediamath|quantcast|scorecardresearch|"
    r"masscan|nmap|nikto|sqlmap|zgrab|censys|shodan|zmeu|nuclei|wpscan|"
    r"dirbuster|gobuster|fuzz|scanner|crawler|spider|headlesschrome",
    re.IGNORECASE,
)

# Rate limiting em memória: IP -> fila de timestamps.
# Observação: funciona por processo. Com múltiplos workers/produção, use
# um armazenamento compartilhado (ex.: Redis).
_hits = defaultdict(deque)


def _cliente_ip():
    encaminhado = request.headers.get("X-Forwarded-For", "")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.remote_addr or "desconhecido"


def _rate_limited(ip):
    agora = time.time()
    janela = _hits[ip]
    limite = agora - _RATE_WINDOW
    while janela and janela[0] < limite:
        janela.popleft()
    janela.append(agora)
    return len(janela) > _RATE_MAX


_PAGINA_BLOQUEIO = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>Acesso bloqueado</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    background: #0e2a1d;
    color: #fff;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
    text-align: center;
  }
  .caixa { max-width: 440px; }
  h1 { font-size: 1.5rem; margin-bottom: 12px; }
  p { color: rgba(255, 255, 255, 0.82); line-height: 1.55; margin-bottom: 8px; }
  .codigo { margin-top: 20px; font-size: 0.8rem; color: rgba(255, 255, 255, 0.5); }
</style>
</head>
<body>
  <main class="caixa">
    <h1>Acesso bloqueado</h1>
    <p>Detectamos um acesso automatizado a esta página.</p>
    <p>Este conteúdo está disponível apenas para usuários humanos.
       Se você acredita que isso é um engano, acesse pelo navegador normalmente.</p>
    <p class="codigo">Referência: acesso automatizado</p>
  </main>
</body>
</html>"""


def _resposta_bloqueio():
    # Status 200 e página alternativa, sem redirecionamento HTTP.
    return Response(_PAGINA_BLOQUEIO, status=200, mimetype="text/html")


def _motivo_bot():
    ua = request.headers.get("User-Agent", "").strip()

    # 1) User-Agent ausente ou muito curto.
    if len(ua) < 8:
        return "user-agent ausente"

    # 2) User-Agent de bot conhecido.
    if _BOT_UA_PATTERNS.search(ua):
        return "user-agent de bot"

    # Estáticos legítimos (CSS/imagens) de um navegador real param por aqui:
    # passam sem rate limit nem checagem de corpo.
    if request.path.startswith("/static/"):
        return None

    # 3) Ausência do cabeçalho Accept (navegadores sempre enviam).
    if not request.headers.get("Accept"):
        return "sem cabecalho accept"

    # 4) Honeypot preenchido (campo oculto que humanos não veem).
    if request.method == "POST" and request.form.get(HONEYPOT_FIELD, "").strip():
        return "honeypot"

    # 5) Rate limit por IP.
    if _rate_limited(_cliente_ip()):
        return "excesso de requisicoes"

    return None


def init_bot_protection(app):
    """Registra o filtro de proteção contra bots na aplicação Flask."""

    @app.before_request
    def _filtrar_bots():
        if _motivo_bot():
            return _resposta_bloqueio()

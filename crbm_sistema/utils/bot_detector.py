# -*- coding: utf-8 -*-
"""
Utilitário de detecção de bots e obtenção de IP real do cliente.
"""

import re

# ── Padrões de User-Agent de bots ────────────────────────────────────────────
BOT_UA_PATTERNS = [
    # Crawlers conhecidos
    r'googlebot', r'bingbot', r'baiduspider', r'yandexbot', r'duckduckbot',
    r'slurp', r'msnbot', r'teoma', r'ia_archiver', r'archive\.org',
    # SEO / marketing bots
    r'semrushbot', r'ahrefsbot', r'mj12bot', r'dotbot', r'rogerbot',
    r'seznambot', r'blexbot', r'petalbot', r'dataforseobot',
    # Redes sociais / preview
    r'facebookexternalhit', r'twitterbot', r'whatsapp', r'telegrambot',
    r'discordbot', r'slackbot', r'linkedinbot', r'pinterestbot',
    # Automação / headless
    r'headlesschrome', r'phantomjs', r'selenium', r'webdriver',
    r'puppeteer', r'playwright', r'cypress', r'nightwatch',
    # HTTP clients (programáticos)
    r'curl\/', r'wget\/', r'python-requests', r'python-urllib',
    r'go-http-client', r'okhttp', r'java\/', r'apache-httpclient',
    r'libwww-perl', r'lwp-', r'mechanize', r'scrapy', r'aiohttp',
    r'httpx', r'axios', r'node-fetch', r'got\/', r'superagent',
    r'guzzle', r'faraday', r'httparty', r'rest-client',
    # Scanners de segurança / fuzzing
    r'nikto', r'nmap', r'masscan', r'zgrab', r'nuclei',
    r'sqlmap', r'dirbuster', r'gobuster', r'wfuzz', r'burpsuite',
    # Outros
    r'postmanruntime', r'insomnia', r'httpie', r'lynx', r'links\/',
    r'w3m\/', r'apachebench', r'vegeta', r'locust', r'k6\/',
    r'load-impact', r'blitz', r'jmeter', r'gatling',
]

_BOT_RE = re.compile('|'.join(BOT_UA_PATTERNS), re.IGNORECASE)

# Headers suspeitos (bots costumam omitir)
REQUIRED_HUMAN_HEADERS = {'Accept-Language'}

# User-Agents muito curtos ou ausentes são suspeitos
MIN_UA_LENGTH = 20


def is_bot(user_agent: str, headers: dict = None) -> bool:
    """
    Retorna True se a requisição parece ser de um bot.
    Critérios:
      1. User-Agent vazio ou muito curto
      2. UA corresponde a padrão conhecido de bot/crawler/ferramenta HTTP
      3. Ausência de Accept-Language (forte indicador de não-browser)
    """
    ua = (user_agent or "").strip()

    # Critério 1: UA ausente ou curto demais
    if len(ua) < MIN_UA_LENGTH:
        return True

    # Critério 2: padrão de bot
    if _BOT_RE.search(ua):
        return True

    # Critério 3: ausência de Accept-Language (browsers sempre enviam)
    if headers is not None:
        if not headers.get('Accept-Language'):
            return True

    return False


def get_client_ip(request) -> str:
    """
    Obtém o IP real do cliente levando em conta proxies/load balancers.
    Prioridade: X-Forwarded-For → X-Real-IP → remote_addr
    """
    # X-Forwarded-For pode ter múltiplos IPs separados por vírgula
    xff = request.headers.get('X-Forwarded-For', '')
    if xff:
        ip = xff.split(',')[0].strip()
        if ip:
            return ip

    xri = request.headers.get('X-Real-IP', '')
    if xri:
        return xri.strip()

    return request.remote_addr or '0.0.0.0'

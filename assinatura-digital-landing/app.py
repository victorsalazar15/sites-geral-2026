import mimetypes
import random
import re
import time

import requests
from flask import Flask, render_template, request

mimetypes.add_type("image/webp", ".webp")

app = Flask(__name__)

APK_DOWNLOAD_URL = "https://controle.confiaro.com/downloads/Assinador-Digital.apk"
EXE_DOWNLOAD_URL = "https://controle.confiaro.com/downloads/AssinadorDigital.exe"
SITE_URL = "https://assinatura-digital.confiaro.com"

# iPhone nao tem aplicativo pra baixar (nunca vai ter, por escolha de projeto
# -- nada de App Store) -- em vez disso a pessoa e mandada direto pro painel
# web que ja existe no mesmo backend (ver Controle parental terminal
# ADM/backend/core/iphone_urls.py). Sem sessao, "/iphone/" redireciona
# sozinho pro login, que por sua vez linka pro cadastro -- entao esse e' o
# ponto de entrada certo pra quem ainda nao tem conta.
IPHONE_SIGNUP_URL = "https://controle.confiaro.com/iphone/"

# Evita que o navegador de quem baixa sirva uma copia antiga em cache do
# instalador: consulta a data de modificacao (ou ETag) do arquivo real no
# servidor de downloads e usa isso como "?v=..." no link. Toda vez que o
# arquivo for atualizado la, o valor muda e o navegador e' obrigado a
# baixar de novo. Guarda em memoria por alguns minutos pra nao bater no
# servidor de downloads a cada visita na pagina; se a checagem falhar por
# qualquer motivo (servidor fora, timeout), cai num valor baseado na hora
# atual - garante no maximo ~1h de cache errado mesmo no pior caso.
#
# O dominio de downloads fica atras de Cloudflare, que guarda uma copia do
# arquivo (e dos headers) por horas. Sem cuidado, a NOSSA propria checagem
# aqui recebe essa resposta cacheada em vez de ir na origem de verdade -
# entao um arquivo novo enviado ao servidor podia demorar horas pra
# aparecer aqui tambem. Por isso a checagem usa um parametro aleatorio
# (?_cbcheck=...), que o Cloudflare nunca tera em cache, forcando ele a
# buscar na origem sempre que agente checa - o link publico final (?v=...)
# continua limpo e cacheavel normalmente pros usuarios de verdade.
_CACHE_BUST_TTL_SECONDS = 300
_cache_bust_state = {}


def _cache_busted_url(url: str, cache_key: str) -> str:
    now = time.time()
    cached = _cache_bust_state.get(cache_key)
    if cached and now - cached["checked_at"] < _CACHE_BUST_TTL_SECONDS:
        return cached["url"]

    version_value = None
    try:
        cache_buster = random.getrandbits(48)
        check_url = f"{url}?_cbcheck={cache_buster}"
        resp = requests.head(
            check_url,
            timeout=4,
            allow_redirects=True,
            headers={"Cache-Control": "no-cache", "Pragma": "no-cache"},
        )
        version_value = resp.headers.get("Last-Modified") or resp.headers.get("ETag")
    except requests.RequestException:
        pass

    if not version_value:
        version_value = time.strftime("%Y%m%d%H")

    version_value = re.sub(r"[^A-Za-z0-9]", "", version_value)[:24] or str(int(now))

    busted_url = f"{url}?v={version_value}"
    _cache_bust_state[cache_key] = {"url": busted_url, "checked_at": now}
    return busted_url

# Palavras-chave simples de User-Agent pra saber se quem visita esta num
# celular/tablet (Android/iOS) - nesse caso o download em destaque deve ser
# o APK, senao (desktop/Windows/Mac/Linux) o destaque vai pro instalador
# do Windows. Feito no servidor (nao em JS) pra funcionar mesmo sem
# JavaScript e nao ter flash de conteudo errado na primeira renderizacao.
MOBILE_UA_HINTS = ("android", "iphone", "ipad", "ipod", "mobile")


IOS_UA_HINTS = ("iphone", "ipad", "ipod")


def _is_mobile_user_agent(user_agent: str) -> bool:
    ua = (user_agent or "").lower()
    return any(hint in ua for hint in MOBILE_UA_HINTS)


def _is_ios_user_agent(user_agent: str) -> bool:
    ua = (user_agent or "").lower()
    return any(hint in ua for hint in IOS_UA_HINTS)


@app.route("/")
def index():
    user_agent = request.headers.get("User-Agent", "")
    is_mobile = _is_mobile_user_agent(user_agent)
    is_ios = _is_ios_user_agent(user_agent)

    apk_url = _cache_busted_url(APK_DOWNLOAD_URL, "apk")
    exe_url = _cache_busted_url(EXE_DOWNLOAD_URL, "exe")

    if is_ios:
        # iPhone/iPad: nao existe app pra baixar -- manda direto pro painel
        # web (cria conta -> cadastra o aparelho -> instala o modulo).
        primary_url, primary_label = IPHONE_SIGNUP_URL, "Criar conta grátis"
        secondary_url, secondary_label = exe_url, "Baixar para Windows"
    elif is_mobile:
        primary_url, primary_label = apk_url, "Baixar para Android"
        secondary_url, secondary_label = exe_url, "Baixar para Windows"
    else:
        primary_url, primary_label = exe_url, "Baixar para Windows"
        secondary_url, secondary_label = apk_url, "Baixar para Android"

    return render_template(
        "index.html",
        apk_url=apk_url,
        exe_url=exe_url,
        iphone_url=IPHONE_SIGNUP_URL,
        primary_url=primary_url,
        primary_label=primary_label,
        secondary_url=secondary_url,
        secondary_label=secondary_label,
        is_mobile=is_mobile,
        is_ios=is_ios,
        site_url=SITE_URL,
        og_image=f"{SITE_URL}/static/img/og-assinatura-digital.webp",
    )


@app.route("/healthz")
def healthz():
    return {"status": "ok"}, 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=7001)

# -*- coding: utf-8 -*-
"""
haia.diretordiploma.com — landing de Apostilamento de Haia e traducao juramentada.

Site proprio, separado do app de diretordiploma.com de proposito: NAO existe aqui
nenhum filtro de bot/humano nem roteamento entre pagina padrao e alternativa. Toda
requisicao recebe a mesma pagina, inclusive crawler de buscador — que e o ponto,
porque esta pagina depende de indexacao.

O WhatsApp de contato vem do banco (tabela diretor_contatos), sempre o do contato
definido em CONTATO_NOME. Fica em cache por CACHE_TTL para nao consultar o banco a
cada visita; se o banco estiver fora do ar, cai no ultimo valor conhecido.

As tags do Google (rastreio e conversao) sao lidas do .env, sem nada chumbado no
codigo — assim da pra usar a MESMA tag de outros sites e trocar so o rotulo de
conversao por pagina. Se as variaveis estiverem vazias, nenhum script de terceiro
e carregado.
"""
from __future__ import annotations

import os
import re
import threading
import time
from urllib.parse import quote

import mysql.connector
from flask import Flask, Response, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_host=1, x_proto=1)

SITE_URL = "https://haia.diretordiploma.com"
CONTATO_NOME = "Victor Salazar"
CACHE_TTL = 300  # segundos

# E-mail exibido no site. E o endereco DO SITE, nao o e-mail pessoal do atendente
# que vem do banco junto com o WhatsApp — por isso fica separado aqui.
EMAIL_CONTATO_PADRAO = "contato@haia.diretordiploma.com"

CONTATO_FALLBACK = {"nome": CONTATO_NOME, "whatsapp": "", "telegram": "", "email": ""}

_cache = {"dados": None, "quando": 0.0}
_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Banco
# ---------------------------------------------------------------------------
def _db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", ""),
        password=os.getenv("DB_PASS", ""),
        database=os.getenv("DB_NAME", ""),
        connection_timeout=5,
    )


def _so_digitos(valor: str) -> str:
    return re.sub(r"\D", "", valor or "")


def get_contato() -> dict:
    """Contato de atendimento vindo do banco, com cache e degradacao suave."""
    agora = time.time()
    with _lock:
        if _cache["dados"] and (agora - _cache["quando"]) < CACHE_TTL:
            return _cache["dados"]

    dados = None
    try:
        conn = _db()
        cur = conn.cursor(dictionary=True)
        cur.execute(
            """
            SELECT nome, whatsapp, telegram, email
              FROM diretor_contatos
             WHERE nome = %s AND inativado = 0
             LIMIT 1
            """,
            (CONTATO_NOME,),
        )
        dados = cur.fetchone()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"[HAIA][contato] falha ao ler do banco: {e}", flush=True)

    if not dados:
        # mantem o ultimo valor bom em vez de derrubar o CTA da pagina
        dados = _cache["dados"] or dict(CONTATO_FALLBACK)

    dados = dict(dados)
    dados["whatsapp_digitos"] = _so_digitos(dados.get("whatsapp"))

    with _lock:
        _cache["dados"] = dados
        _cache["quando"] = agora
    return dados


# ---------------------------------------------------------------------------
# Google: rastreio e conversao (tudo vindo do .env)
# ---------------------------------------------------------------------------
def _lista_env(nome: str) -> list:
    """Le uma variavel que aceita varios IDs separados por virgula."""
    bruto = os.getenv(nome, "") or ""
    return [p.strip() for p in bruto.split(",") if p.strip()]


def get_google() -> dict:
    """
    GOOGLE_TAG_ID        tag principal do gtag.js (G-XXXX do GA4 ou AW-XXXX do Ads).
                         Aceita mais de um separado por virgula — util pra reaproveitar
                         a mesma tag usada nos outros sites (passaporte, consultoria...).
    GOOGLE_ADS_ID        conta do Google Ads, ex.: AW-123456789
    GOOGLE_ADS_LABEL     rotulo da conversao DESTA pagina, ex.: AbC-D_efGh
    GOOGLE_EVENTO_ZAP    nome do evento GA4 disparado no clique do WhatsApp

    Vazio em GOOGLE_TAG_ID = nenhum script de terceiro e carregado na pagina.
    """
    tags = _lista_env("GOOGLE_TAG_ID")
    ads_id = (os.getenv("GOOGLE_ADS_ID", "") or "").strip()
    ads_label = (os.getenv("GOOGLE_ADS_LABEL", "") or "").strip()

    # o Ads so entra no config se ainda nao estiver na lista principal
    if ads_id and ads_id not in tags:
        tags.append(ads_id)

    envio_conversao = f"{ads_id}/{ads_label}" if (ads_id and ads_label) else ""

    # valor/moeda vao junto com a conversao, como no snippet que o Ads gera.
    # Serve so para o relatorio: nao e o valor do servico, e um peso fixo por lead.
    try:
        valor = float((os.getenv("GOOGLE_ADS_VALOR", "") or "1.0").replace(",", "."))
    except ValueError:
        valor = 1.0

    return {
        "tags": tags,
        "ativo": bool(tags),
        "conversao_zap": envio_conversao,
        "evento_zap": (os.getenv("GOOGLE_EVENTO_ZAP", "") or "clique_whatsapp").strip(),
        "valor": valor,
        "moeda": (os.getenv("GOOGLE_ADS_MOEDA", "") or "BRL").strip(),
    }


MENSAGEM_PADRAO = (
    "Ola! Vim pelo site e preciso de ajuda com Apostila de Haia "
    "e traducao juramentada."
)


@app.context_processor
def injeta_contexto():
    contato = get_contato()
    numero = contato.get("whatsapp_digitos") or ""
    link = f"https://wa.me/{numero}?text={quote(MENSAGEM_PADRAO)}" if numero else ""
    return {
        "contato": contato,
        "whatsapp_link": link,
        "site_url": SITE_URL,
        "google": get_google(),
        "email_contato": (os.getenv("EMAIL_CONTATO", "") or EMAIL_CONTATO_PADRAO).strip(),
    }


# ---------------------------------------------------------------------------
# Rotas
# ---------------------------------------------------------------------------
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/robots.txt")
def robots():
    corpo = f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n"
    return Response(corpo, mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap():
    corpo = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url>\n    <loc>{SITE_URL}/</loc>\n"
        "    <changefreq>weekly</changefreq>\n    <priority>1.0</priority>\n  </url>\n"
        "</urlset>\n"
    )
    return Response(corpo, mimetype="application/xml")


@app.route("/saude")
def saude():
    """Checagem rapida: contato veio do banco? tags do Google configuradas?"""
    c = get_contato()
    g = get_google()
    return {
        "ok": True,
        "contato_carregado": bool(c.get("whatsapp_digitos")),
        "nome": c.get("nome", ""),
        "google_tags": len(g["tags"]),
        "conversao_zap_configurada": bool(g["conversao_zap"]),
    }


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=2527, debug=False)

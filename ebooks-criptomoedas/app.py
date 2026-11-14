"""
Site jurídico especializado em criptoativos - captura de leads.

Pilha: Flask + SQLite (stdlib) + Jinja2.
Recursos: páginas de SEO com schema JSON-LD, sitemap/robots dinâmicos,
formulário de contato com proteção anti-bot (honeypot, trava de tempo com
token assinado e limite por IP), armazenamento em SQLite e painel admin
protegido por senha.

Execução local:
    pip install -r requirements.txt
    python app.py
Depois abra http://127.0.0.1:5000
"""

import csv
import io
import json
import os
import re
import sqlite3
import time
from datetime import datetime, timezone
from functools import wraps

from flask import (
    Flask, g, render_template, request, redirect, url_for, session,
    flash, abort, Response, make_response,
)
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.middleware.proxy_fix import ProxyFix

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "leads.db")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "dev-inseguro-troque-no-.env"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # Em produção (HTTPS) defina SESSION_COOKIE_SECURE=1 no .env.
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "0") == "1",
    MAX_CONTENT_LENGTH=256 * 1024,  # 256 KB: o formulário não precisa de mais
)

# Atrás do proxy reverso do aaPanel/nginx: confia nos cabeçalhos X-Forwarded-*
# para enxergar o IP real do visitante e o esquema (http/https).
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# --- Identidade e contato (vem do .env; há padrões para rodar na hora) ---
SITE = {
    "brand": os.environ.get("SITE_BRAND", "Nome do Escritório"),
    "lawyer": os.environ.get("SITE_LAWYER", "Dr(a). Nome do Advogado"),
    "oab": os.environ.get("SITE_OAB", "OAB/UF 000.000"),
    "cnpj": os.environ.get("SITE_CNPJ", ""),
    "city": os.environ.get("SITE_CITY", "São Paulo/SP"),
    "whatsapp": os.environ.get("SITE_WHATSAPP", "5511999999999"),
    "email": os.environ.get("SITE_EMAIL", "contato@seudominio.com.br"),
    "phone": os.environ.get("SITE_PHONE", "(11) 99999-9999"),
    "domain": os.environ.get("SITE_DOMAIN", "https://www.seudominio.com.br").rstrip("/"),
    "tiktok": os.environ.get("SITE_TIKTOK", ""),
    "youtube": os.environ.get("SITE_YOUTUBE", ""),
    "linkedin": os.environ.get("SITE_LINKEDIN", ""),
}

# Enderecos fisicos do escritorio. Ficam aqui (nao no .env) porque dificilmente
# mudam e aparecem no SEO/schema. Para mudar, edite esta lista e reinicie.
ADDRESSES = [
    {
        "city": "Uberlândia",
        "state": "MG",
        "street": "Rua Duque de Caxias, 450",
        "room": "Sala 1210",
        "neighborhood": "Centro",
    },
    {
        "city": "Itumbiara",
        "state": "GO",
        "street": "R. Franklin Xavier, 351",
        "room": "Sala 04",
        "neighborhood": "Setor Central",
    },
]

# --- Rastreio e conversao do Google (vem do .env; vazio = desativado) ---
# Com os campos vazios nada e carregado: o site funciona sem nenhum script
# do Google. Preencha no .env e reinicie para ativar.
ANALYTICS = {
    # ID que carrega o gtag.js (ex: AW-123456789 do Google Ads, ou G-XXXX do GA4).
    "google_tag_id": os.environ.get("GOOGLE_TAG_ID", "").strip(),
    # ID do GA4, se for diferente do acima. Opcional.
    "ga4_id": os.environ.get("GA4_ID", "").strip(),
    # Conversao geral (fallback): usada no WhatsApp E no formulario quando nao
    # houver rotulo especifico abaixo. Formato: AW-123456789/AbCdEfGhIjKl
    "ads_conversion": os.environ.get("GOOGLE_ADS_CONVERSION", "").strip(),
    # Rotulos especificos (opcionais). Se definidos, substituem o geral.
    "ads_conversion_whatsapp": os.environ.get("GOOGLE_ADS_CONVERSION_WHATSAPP", "").strip(),
    "ads_conversion_form": os.environ.get("GOOGLE_ADS_CONVERSION_FORM", "").strip(),
}
# Valor efetivo de cada evento: o especifico, ou o geral como fallback.
ANALYTICS["conv_whatsapp"] = ANALYTICS["ads_conversion_whatsapp"] or ANALYTICS["ads_conversion"]
ANALYTICS["conv_form"] = ANALYTICS["ads_conversion_form"] or ANALYTICS["ads_conversion"]

ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
_env_hash = os.environ.get("ADMIN_PASSWORD_HASH", "").strip()
if _env_hash:
    ADMIN_PASSWORD_HASH = _env_hash
else:
    # Fallback de desenvolvimento: usuário "admin" / senha "admin".
    # NUNCA use isso em produção - defina ADMIN_PASSWORD_HASH no .env.
    ADMIN_PASSWORD_HASH = generate_password_hash("admin")
    print("[AVISO] ADMIN_PASSWORD_HASH nao definido. Usando senha padrao 'admin'. "
          "Defina um hash real no .env antes de publicar.")

# Assinador do token do formulário (trava de tempo + integridade)
_form_signer = URLSafeTimedSerializer(app.config["SECRET_KEY"], salt="lead-form-v1")

# Limite simples de envios por IP (em memória; suficiente para 1 processo)
_RATE = {}
_RATE_MAX = 5          # envios permitidos
_RATE_WINDOW = 3600    # por hora


# ==========================================================================
# Opções do formulário
# ==========================================================================
SERVICO_OPCOES = [
    "Imposto de Renda / Declaração de cripto",
    "Herança e sucessão de criptoativos",
    "Proteção patrimonial / holding",
    "Defesa ou recuperação (golpe, bloqueio, fraude)",
    "Outro assunto",
]


# ==========================================================================
# Banco de dados
# ==========================================================================
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL;")
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS leads (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at  TEXT NOT NULL,
            nome        TEXT NOT NULL,
            email       TEXT NOT NULL,
            telefone    TEXT NOT NULL,
            servico     TEXT,
            mensagem    TEXT,
            origem      TEXT,
            ip          TEXT,
            user_agent  TEXT,
            status      TEXT NOT NULL DEFAULT 'novo'
        )
        """
    )
    con.commit()
    con.close()


# ==========================================================================
# Helpers
# ==========================================================================
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def client_ip():
    # Em produção atrás de proxy, confie no primeiro IP do X-Forwarded-For.
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.remote_addr or "0.0.0.0"


def rate_ok(ip):
    now = time.time()
    hits = [t for t in _RATE.get(ip, []) if now - t < _RATE_WINDOW]
    if len(hits) >= _RATE_MAX:
        _RATE[ip] = hits
        return False
    hits.append(now)
    _RATE[ip] = hits
    return True


def new_form_token():
    return _form_signer.dumps("ok")


def form_token_valid(token):
    """Valida o token: assinatura correta, não expirado e preenchido em >= 2s."""
    if not token:
        return False
    try:
        _, issued = _form_signer.loads(token, max_age=7200, return_timestamp=True)
    except (BadSignature, SignatureExpired):
        return False
    age = (datetime.now(timezone.utc) - issued).total_seconds()
    return age >= 2.0  # humano não preenche em menos de 2 segundos


def legal_service_jsonld():
    """Schema LegalService aplicado a todas as páginas."""
    data = {
        "@context": "https://schema.org",
        "@type": "LegalService",
        "name": SITE["brand"],
        "url": SITE["domain"] + "/",
        "description": "Assessoria jurídica especializada em criptoativos: "
                       "imposto de renda, herança e sucessão, proteção patrimonial "
                       "e defesa em casos envolvendo criptomoedas.",
        "areaServed": "BR",
        "telephone": SITE["phone"],
        "email": SITE["email"],
        "address": [
            {"@type": "PostalAddress",
             "streetAddress": f"{a['street']} - {a['room']} - {a['neighborhood']}",
             "addressLocality": a["city"], "addressRegion": a["state"],
             "addressCountry": "BR"}
            for a in ADDRESSES
        ],
        "knowsAbout": [
            "Imposto de renda sobre criptomoedas", "Declaração de criptoativos",
            "Herança de criptomoedas", "Planejamento sucessório",
            "Holding e proteção patrimonial", "Direito e criptoativos",
        ],
    }
    same_as = [u for u in (SITE["linkedin"], SITE["youtube"], SITE["tiktok"]) if u]
    if same_as:
        data["sameAs"] = same_as
    return json.dumps(data, ensure_ascii=False)


def faq_jsonld(pairs):
    return json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in pairs
        ],
    }, ensure_ascii=False)


def breadcrumb_jsonld(trail):
    return json.dumps({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name,
             "item": SITE["domain"] + path}
            for i, (name, path) in enumerate(trail)
        ],
    }, ensure_ascii=False)


def _assets_version():
    """Cache-bust automatico: usa o mtime mais recente entre CSS e JS como ?v=
    na URL. Trocar qualquer um invalida o cache do navegador/nginx sem precisar
    purge manual."""
    try:
        paths = [
            os.path.join(BASE_DIR, "static", "css", "style.css"),
            os.path.join(BASE_DIR, "static", "js", "main.js"),
        ]
        return str(int(max(os.path.getmtime(p) for p in paths)))
    except OSError:
        return "1"


@app.context_processor
def inject_globals():
    whats_num = re.sub(r"\D", "", SITE["whatsapp"])
    whats_msg = "Ola, vim pelo site e gostaria de falar sobre assessoria juridica em criptoativos."
    return {
        "site": SITE,
        "addresses": ADDRESSES,
        "analytics": ANALYTICS,
        "current_year": datetime.now().year,
        "whatsapp_link": f"https://wa.me/{whats_num}?text={whats_msg.replace(' ', '%20')}",
        "legal_jsonld": legal_service_jsonld(),
        "assets_version": _assets_version(),
    }


@app.after_request
def security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "SAMEORIGIN"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return resp


# ==========================================================================
# Páginas públicas
# ==========================================================================
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/imposto-de-renda-criptomoedas")
def imposto():
    faq = [
        ("Preciso declarar criptomoedas mesmo sem ter vendido?",
         "Sim. A posse de criptoativos cujo custo de aquisição atinge o limite "
         "previsto pela Receita Federal deve ser informada na ficha de Bens e "
         "Direitos, independentemente de ter havido venda ou lucro."),
        ("Como funciona o imposto sobre o ganho com cripto?",
         "O ganho de capital na alienação de criptoativos pode ser tributável "
         "conforme as regras vigentes e o volume movimentado. As alíquotas e os "
         "limites mudam com frequência, por isso cada caso deve ser avaliado."),
        ("O que é a DeCripto e como ela me afeta?",
         "É a declaração de criptoativos que amplia o cruzamento de dados da "
         "Receita, inclusive de operações em corretoras no exterior. Com mais "
         "informação disponível ao Fisco, a regularização prévia reduz o risco "
         "de malha fina."),
        ("Movimento em várias corretoras e carteiras. Dá para organizar?",
         "Sim. Fazemos a reconciliação das operações entre exchanges, carteiras "
         "e redes para apurar corretamente o que deve ser declarado e recolhido."),
    ]
    return render_template(
        "servico.html",
        page={
            "slug": "imposto-de-renda-criptomoedas",
            "h1": "Imposto de Renda sobre Criptomoedas",
            "lead": "Declaração, apuração e regularização de criptoativos com "
                    "segurança diante da Receita Federal.",
            "seo_title": "Imposto de Renda sobre Criptomoedas | Advogado Especialista",
            "seo_desc": "Assessoria jurídica para declarar criptomoedas no imposto "
                        "de renda, apurar ganhos, lidar com a DeCripto e regularizar "
                        "pendências com a Receita Federal.",
            "intro": [
                "Quem movimenta criptoativos no Brasil enfrenta regras que mudam "
                "todos os anos e um cruzamento de dados cada vez maior por parte "
                "da Receita Federal. Declarar de forma incorreta - ou deixar de "
                "declarar - expõe o contribuinte à malha fina, multas e autuações.",
                "Nossa atuação abrange a declaração de posse na ficha de Bens e "
                "Direitos, a apuração de ganho de capital, a reconciliação de "
                "operações entre corretoras nacionais e estrangeiras e a "
                "regularização de exercícios anteriores.",
            ],
            "topics": [
                ("Declaração anual", "Preenchimento correto de posse e operações "
                 "de criptoativos na declaração de imposto de renda."),
                ("Ganho de capital", "Apuração de lucro, emissão de DARF e "
                 "orientação sobre limites e alíquotas vigentes."),
                ("Corretoras no exterior", "Tratamento de ativos mantidos fora do "
                 "país à luz da legislação aplicável."),
                ("Regularização", "Correção de exercícios anteriores e redução de "
                 "exposição à malha fina e autuações."),
            ],
            "faq": faq,
        },
        page_jsonld=faq_jsonld(faq),
        crumb_jsonld=breadcrumb_jsonld([
            ("Início", "/"),
            ("Imposto de Renda sobre Criptomoedas", "/imposto-de-renda-criptomoedas"),
        ]),
    )


@app.route("/heranca-e-sucessao-de-criptoativos")
def heranca():
    faq = [
        ("O que acontece com minhas criptomoedas se eu falecer sem planejamento?",
         "Sem instruções e acesso às chaves, os ativos podem se tornar "
         "irrecuperáveis. A blockchain não devolve o que não tem chave. O "
         "planejamento prévio é o que garante a transmissão aos herdeiros."),
        ("Cripto entra no inventário?",
         "Sim. Criptoativos integram o patrimônio e devem ser considerados na "
         "sucessão, com reflexos inclusive de ITCMD, conforme o estado."),
        ("Multisig e testamento ajudam na sucessão?",
         "São ferramentas comuns nesse planejamento. A estrutura adequada depende "
         "do perfil do patrimônio e dos objetivos da família, e deve unir solução "
         "técnica e jurídica."),
        ("Como manter sigilo e segurança no planejamento?",
         "Desenhamos o plano para que os herdeiros tenham acesso no momento certo, "
         "sem expor chaves em vida, equilibrando segurança, sigilo e validade "
         "jurídica."),
    ]
    return render_template(
        "servico.html",
        page={
            "slug": "heranca-e-sucessao-de-criptoativos",
            "h1": "Herança e Sucessão de Criptoativos",
            "lead": "Planejamento sucessório para que seu patrimônio em cripto "
                    "chegue a quem você decidir, sem perdas irreversíveis.",
            "seo_title": "Herança e Sucessão de Criptomoedas | Planejamento Sucessório",
            "seo_desc": "Planejamento sucessório de criptoativos: inventário, "
                        "testamento, multisig e holding para transmitir bitcoin e "
                        "criptomoedas aos herdeiros com segurança jurídica.",
            "intro": [
                "A maioria de quem possui criptoativos se preocupa com o destino "
                "desse patrimônio em caso de falecimento, mas poucos têm um plano. "
                "Diferente de um bem comum, cripto sem acesso às chaves pode se "
                "perder para sempre.",
                "Estruturamos o planejamento sucessório unindo o lado jurídico "
                "(testamento, inventário, ITCMD, holding) ao lado técnico (acesso "
                "seguro às chaves, multisig), para que a transmissão ocorra sem "
                "expor o patrimônio em vida.",
            ],
            "topics": [
                ("Planejamento prévio", "Estruturação da transmissão antes que o "
                 "problema aconteça."),
                ("Testamento e inventário", "Instrumentos jurídicos adequados à "
                 "realidade dos criptoativos."),
                ("Multisig e acesso", "Orientação sobre acesso seguro às chaves "
                 "pelos herdeiros no momento certo."),
                ("ITCMD e holding", "Avaliação tributária e estruturas para "
                 "eficiência e proteção."),
            ],
            "faq": faq,
        },
        page_jsonld=faq_jsonld(faq),
        crumb_jsonld=breadcrumb_jsonld([
            ("Início", "/"),
            ("Herança e Sucessão de Criptoativos", "/heranca-e-sucessao-de-criptoativos"),
        ]),
    )


@app.route("/protecao-patrimonial-e-holding-cripto")
def protecao():
    faq = [
        ("Holding faz sentido para quem tem muito em cripto?",
         "Pode fazer, dependendo do volume, dos objetivos e do perfil do "
         "patrimônio. A estrutura precisa ser desenhada caso a caso, com análise "
         "tributária e societária."),
        ("Proteção patrimonial é o mesmo que esconder bens?",
         "Não. Trata-se de organizar o patrimônio de forma lícita e transparente, "
         "com eficiência tributária e segurança jurídica, sempre dentro da lei."),
        ("Pessoa física ou jurídica para operar cripto?",
         "Depende do caso. Avaliamos os reflexos tributários e operacionais de "
         "cada opção antes de recomendar uma estrutura."),
    ]
    return render_template(
        "servico.html",
        page={
            "slug": "protecao-patrimonial-e-holding-cripto",
            "h1": "Proteção Patrimonial e Holding Cripto",
            "lead": "Organize e proteja seu patrimônio em criptoativos de forma "
                    "lícita, eficiente e segura.",
            "seo_title": "Proteção Patrimonial e Holding para Criptomoedas",
            "seo_desc": "Estruturação patrimonial e holding para criptoativos: "
                        "eficiência tributária, organização societária e segurança "
                        "jurídica para quem movimenta cripto.",
            "intro": [
                "Patrimônio relevante em criptoativos pede organização. A estrutura "
                "certa traz eficiência tributária, clareza societária e proteção, "
                "sempre de forma lícita e transparente.",
                "Avaliamos o cenário, os objetivos e o volume para recomendar a "
                "estrutura mais adequada, do regime de pessoa física a modelos de "
                "holding.",
            ],
            "topics": [
                ("Diagnóstico", "Análise do patrimônio, do perfil de operação e "
                 "dos objetivos."),
                ("Estruturação", "Desenho de pessoa física, jurídica ou holding "
                 "conforme o caso."),
                ("Eficiência tributária", "Organização dentro da lei para reduzir "
                 "ineficiências."),
                ("Governança", "Regras claras de administração e sucessão do "
                 "patrimônio."),
            ],
            "faq": faq,
        },
        page_jsonld=faq_jsonld(faq),
        crumb_jsonld=breadcrumb_jsonld([
            ("Início", "/"),
            ("Proteção Patrimonial e Holding Cripto", "/protecao-patrimonial-e-holding-cripto"),
        ]),
    )


@app.route("/defesa-e-recuperacao-em-casos-cripto")
def recuperacao():
    faq = [
        ("Fui vítima de golpe com criptomoedas. Dá para agir?",
         "Cada caso exige análise, mas há medidas jurídicas possíveis, do "
         "registro adequado dos fatos às ações cíveis e criminais cabíveis. "
         "Agir rápido aumenta as chances."),
        ("Minha conta ou valores foram bloqueados. O que fazer?",
         "Avaliamos a origem do bloqueio e as medidas para defesa dos seus "
         "direitos, inclusive judicialmente quando necessário."),
        ("Vocês garantem a recuperação dos valores?",
         "Nenhum profissional sério garante resultado. Atuamos tecnicamente para "
         "buscar o melhor desfecho possível dentro do que a lei permite."),
    ]
    return render_template(
        "servico.html",
        page={
            "slug": "defesa-e-recuperacao-em-casos-cripto",
            "h1": "Defesa e Recuperação em Casos com Cripto",
            "lead": "Assessoria em golpes, fraudes, bloqueios e disputas "
                    "envolvendo criptoativos.",
            "seo_title": "Advogado para Golpe e Recuperação de Criptomoedas",
            "seo_desc": "Defesa jurídica em golpes, fraudes, bloqueios e disputas "
                        "com criptomoedas. Análise do caso e medidas cíveis e "
                        "criminais cabíveis.",
            "intro": [
                "O Brasil está entre os países com mais incidentes envolvendo "
                "investidores de cripto. Golpes de engenharia social, fraudes e "
                "bloqueios exigem resposta jurídica rápida e técnica.",
                "Analisamos o caso, orientamos sobre as providências imediatas e "
                "conduzimos as medidas cíveis e criminais cabíveis em busca do "
                "melhor desfecho possível.",
            ],
            "topics": [
                ("Análise do caso", "Avaliação dos fatos, provas e caminhos "
                 "jurídicos disponíveis."),
                ("Providências imediatas", "Orientação sobre o que fazer nas "
                 "primeiras horas."),
                ("Medidas cíveis", "Ações para busca de reparação quando cabíveis."),
                ("Esfera criminal", "Encaminhamento das providências criminais "
                 "aplicáveis."),
            ],
            "faq": faq,
        },
        page_jsonld=faq_jsonld(faq),
        crumb_jsonld=breadcrumb_jsonld([
            ("Início", "/"),
            ("Defesa e Recuperação em Casos com Cripto", "/defesa-e-recuperacao-em-casos-cripto"),
        ]),
    )


@app.route("/sobre")
def sobre():
    return render_template("sobre.html")


@app.route("/contato", methods=["GET", "POST"])
def contato():
    if request.method == "POST":
        return handle_lead(origem="pagina-contato")
    return render_template(
        "contato.html",
        form_token=new_form_token(),
        servicos=SERVICO_OPCOES,
        values={},
        errors={},
    )


def handle_lead(origem):
    form = request.form
    ip = client_ip()

    # 1) Honeypot: campo oculto que humano não preenche.
    if form.get("empresa_site", "").strip():
        # Responde como sucesso para não ensinar o bot, mas não grava nada.
        return redirect(url_for("obrigado"))

    # 2) Trava de tempo + token assinado.
    if not form_token_valid(form.get("form_token", "")):
        flash("Não foi possível validar o envio. Recarregue a página e tente de novo.", "erro")
        return render_template("contato.html", form_token=new_form_token(),
                               servicos=SERVICO_OPCOES, values=form, errors={}), 400

    # 3) Limite por IP.
    if not rate_ok(ip):
        flash("Muitos envios em pouco tempo. Tente novamente mais tarde.", "erro")
        return render_template("contato.html", form_token=new_form_token(),
                               servicos=SERVICO_OPCOES, values=form, errors={}), 429

    # 4) Validação dos campos.
    nome = form.get("nome", "").strip()
    email = form.get("email", "").strip()
    telefone = form.get("telefone", "").strip()
    servico = form.get("servico", "").strip()
    mensagem = form.get("mensagem", "").strip()
    consent = form.get("consent", "")

    errors = {}
    if len(nome) < 2:
        errors["nome"] = "Informe seu nome."
    if not EMAIL_RE.match(email):
        errors["email"] = "Informe um e-mail válido."
    if len(re.sub(r"\D", "", telefone)) < 10:
        errors["telefone"] = "Informe um WhatsApp/telefone válido com DDD."
    if not consent:
        errors["consent"] = "É preciso concordar com o uso dos dados para contato."

    if errors:
        return render_template("contato.html", form_token=new_form_token(),
                               servicos=SERVICO_OPCOES, values=form, errors=errors), 400

    db = get_db()
    db.execute(
        "INSERT INTO leads (created_at, nome, email, telefone, servico, mensagem, "
        "origem, ip, user_agent, status) VALUES (?,?,?,?,?,?,?,?,?, 'novo')",
        (datetime.now(timezone.utc).isoformat(timespec="seconds"), nome[:120],
         email[:160], telefone[:40], servico[:120], mensagem[:4000], origem, ip,
         request.headers.get("User-Agent", "")[:400]),
    )
    db.commit()
    return redirect(url_for("obrigado"))


@app.route("/mensagem-recebida")
def obrigado():
    return render_template("obrigado.html")


# ==========================================================================
# SEO técnico
# ==========================================================================
@app.route("/robots.txt")
def robots_txt():
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        f"Sitemap: {SITE['domain']}/sitemap.xml\n"
    )
    return Response(body, mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap_xml():
    paths = [
        "/", "/imposto-de-renda-criptomoedas",
        "/heranca-e-sucessao-de-criptoativos",
        "/protecao-patrimonial-e-holding-cripto",
        "/defesa-e-recuperacao-em-casos-cripto", "/sobre", "/contato",
    ]
    today = datetime.now().strftime("%Y-%m-%d")
    items = "".join(
        f"<url><loc>{SITE['domain']}{p}</loc><lastmod>{today}</lastmod>"
        f"<changefreq>weekly</changefreq>"
        f"<priority>{'1.0' if p == '/' else '0.8'}</priority></url>"
        for p in paths
    )
    xml = ('<?xml version="1.0" encoding="UTF-8"?>'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           f"{items}</urlset>")
    return Response(xml, mimetype="application/xml")


# ==========================================================================
# Painel administrativo
# ==========================================================================
def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if not session.get("admin"):
            return redirect(url_for("admin_login", next=request.path))
        return view(*a, **kw)
    return wrapped


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = os.urandom(16).hex()
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


def check_csrf():
    return request.form.get("csrf", "") == session.get("csrf", "")


@app.route("/admin", methods=["GET"])
def admin_home():
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        user = request.form.get("user", "")
        pwd = request.form.get("password", "")
        if user == ADMIN_USER and check_password_hash(ADMIN_PASSWORD_HASH, pwd):
            session.clear()
            session["admin"] = True
            return redirect(request.args.get("next") or url_for("admin_dashboard"))
        flash("Usuário ou senha inválidos.", "erro")
    return render_template("admin/login.html")


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


@app.route("/admin/leads")
@login_required
def admin_dashboard():
    status = request.args.get("status", "")
    q = request.args.get("q", "").strip()
    sql = "SELECT * FROM leads"
    clauses, params = [], []
    if status in ("novo", "contatado", "cliente", "descartado"):
        clauses.append("status = ?")
        params.append(status)
    if q:
        clauses.append("(nome LIKE ? OR email LIKE ? OR telefone LIKE ?)")
        params += [f"%{q}%", f"%{q}%", f"%{q}%"]
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY id DESC"
    leads = get_db().execute(sql, params).fetchall()

    counts = {r["status"]: r["n"] for r in get_db().execute(
        "SELECT status, COUNT(*) n FROM leads GROUP BY status")}
    total = get_db().execute("SELECT COUNT(*) n FROM leads").fetchone()["n"]
    return render_template("admin/dashboard.html", leads=leads, counts=counts,
                           total=total, status=status, q=q)


@app.route("/admin/leads/<int:lead_id>/status", methods=["POST"])
@login_required
def admin_status(lead_id):
    if not check_csrf():
        abort(400)
    novo = request.form.get("novo_status", "")
    if novo in ("novo", "contatado", "cliente", "descartado"):
        db = get_db()
        db.execute("UPDATE leads SET status = ? WHERE id = ?", (novo, lead_id))
        db.commit()
    return redirect(request.referrer or url_for("admin_dashboard"))


@app.route("/admin/leads/<int:lead_id>/delete", methods=["POST"])
@login_required
def admin_delete(lead_id):
    if not check_csrf():
        abort(400)
    db = get_db()
    db.execute("DELETE FROM leads WHERE id = ?", (lead_id,))
    db.commit()
    flash("Lead removido.", "ok")
    return redirect(request.referrer or url_for("admin_dashboard"))


@app.route("/admin/export.csv")
@login_required
def admin_export():
    rows = get_db().execute("SELECT * FROM leads ORDER BY id DESC").fetchall()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "data", "nome", "email", "telefone", "servico",
                "mensagem", "origem", "ip", "status"])
    for r in rows:
        w.writerow([r["id"], r["created_at"], r["nome"], r["email"], r["telefone"],
                    r["servico"], r["mensagem"], r["origem"], r["ip"], r["status"]])
    out = make_response(buf.getvalue())
    out.headers["Content-Type"] = "text/csv; charset=utf-8"
    out.headers["Content-Disposition"] = "attachment; filename=leads.csv"
    return out


# ==========================================================================
# Erros
# ==========================================================================
@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


# Garante o schema do banco mesmo quando rodar via servidor WSGI (gunicorn etc.)
init_db()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)

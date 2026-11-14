"""
Acompanhamento de Solicitacao de Registro - servidor local (Flask + SQLite).

Duas telas:
  /          -> consulta publica por numero de protocolo
  /admin     -> painel para marcar o progresso e o status (protegido por senha)

Os registros ficam em um banco SQLite (registros.db) gerado automaticamente na
primeira execucao. O que o admin altera aparece automaticamente para quem esta
consultando (a tela de consulta faz polling).

Uso:
    python app.py
    Consulta:  http://127.0.0.1:7788/
    Admin:     http://127.0.0.1:7788/admin

"""
from __future__ import annotations

import hmac
import json
import os
import secrets
import sqlite3
import threading
import urllib.parse
import urllib.request
from datetime import datetime
from functools import wraps

from flask import (Flask, abort, jsonify, redirect, render_template, request,
                   session, url_for)

app = Flask(__name__)
# Chave de sessao: so precisa ser estavel enquanto o processo roda (login local).
app.secret_key = os.environ.get("REGISTRO_SECRET") or secrets.token_hex(32)

# Senhas aceitas no painel admin (qualquer uma delas faz login).
ADMIN_SENHAS = ("Scorpion@247866", "Teste@1234")

# URL publica usada nos previews de redes sociais (Open Graph / Twitter Card).
# Pode ser sobrescrita por variavel de ambiente ao implantar em outro dominio.
BASE_URL = os.environ.get("REGISTRO_BASE_URL", "https://confea.conselho.site").rstrip("/")

# reCAPTCHA v2 ("nao sou um robo"). A chave do site e publica (vai no HTML); a
# chave secreta NAO deve ficar no codigo - e lida da variavel de ambiente
# RECAPTCHA_SECRET (definida no servico systemd na VPS). Sem a secret definida,
# a validacao e apenas ignorada (o formulario continua funcionando).
RECAPTCHA_SITE_KEY = os.environ.get(
    "RECAPTCHA_SITE_KEY", "6LdWLuQtAAAAAMrw9HkoKKHuI2HVCboa8b09Klzo"
)
RECAPTCHA_SECRET = os.environ.get("RECAPTCHA_SECRET", "")
RECAPTCHA_VERIFY_URL = "https://www.google.com/recaptcha/api/siteverify"

# Crawlers de redes sociais que precisam acessar a pagina para montar o preview
# (cartao com imagem). Sao liberados mesmo com o bloqueio geral a buscadores.
BOTS_SOCIAIS = (
    "facebookexternalhit", "facebot", "twitterbot", "linkedinbot",
    "whatsapp", "telegrambot", "discordbot", "slackbot", "pinterest",
    "redditbot", "skypeuripreview", "embedly", "vkshare",
)

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registros.db")
_lock = threading.Lock()


def _eh_bot_social() -> bool:
    # Identifica, pelo User-Agent, os robos de preview de redes sociais.
    ua = (request.headers.get("User-Agent") or "").lower()
    return any(bot in ua for bot in BOTS_SOCIAIS)

# Campos de dados de cada solicitacao (alem do protocolo e dos campos de controle).
CAMPOS = [
    "profissional", "cpf", "rg", "rg_uf", "data_nascimento",
    "curso", "data_conclusao", "cab", "responsavel", "tipo", "data_solicitacao",
    "rnp",
]

# ---------------------------------------------------------------------------
# Fases do PROGRESSO, em ordem. Sao neutras: nao mudam de cor conforme o
# resultado. A 4a (penultima) e o envio para a universidade; a 5a e a ultima.
# ---------------------------------------------------------------------------
FASES = [
    {"titulo": "Solicitação recebida",
     "descricao": "Protocolo gerado e documentação recebida pelo sistema."},
    {"titulo": "Em conferência pelo órgão competente",
     "descricao": "Conferência documental inicial pelo CREA responsável."},
    {"titulo": "Em análise",
     "descricao": "Análise técnica das atribuições e do histórico acadêmico."},
    {"titulo": "Documentação enviada à universidade",
     "descricao": "Documentação encaminhada à instituição de ensino para validação."},
    {"titulo": "Conclusão",
     "descricao": "Encerramento da solicitação e comunicado ao profissional."},
]

TOTAL_FASES = len(FASES)

# Status GERAL da pagina (aparece uma unica vez, no topo).
STATUS = {
    "analise":    {"rotulo": "Em Análise", "classe": "analise"},
    "deferido":   {"rotulo": "Deferido",    "classe": "deferido"},
    "indeferido": {"rotulo": "Indeferido",  "classe": "indeferido"},
}

# Registros iniciais gravados no banco na primeira execucao.
SEED = {
    "PR1005502026": {
        "profissional": "MARCOS ANTONIO DE OLIVEIRA",
        "cpf": "091.362.658-96",
        "rg": "17.679.286-9",
        "rg_uf": "SP",
        "data_nascimento": "04/10/1968",
        "curso": "Bacharelado em Engenharia Civil",
        "data_conclusao": "30/06/2026",
        "cab": "Registro Profissional",
        "responsavel": "Crea - SP",
        "tipo": "Registro com diploma - RU",
        "data_solicitacao": "08/09/2026",
        "rnp": "2612004538",
        "status": "analise",
        "fase_atual": 2,
        "atualizado_em": "05/10/2026 16:34",
    },
    "PR1004412026": {
        "profissional": "JULIANA PRADO CARVALHO",
        "cpf": "324.118.770-05",
        "rg": "28.450.912-7",
        "rg_uf": "SP",
        "data_nascimento": "12/03/1995",
        "curso": "Bacharelado em Engenharia Mecânica",
        "data_conclusao": "15/12/2025",
        "cab": "Registro Profissional",
        "responsavel": "Crea - SP",
        "tipo": "Registro com diploma - RU",
        "data_solicitacao": "21/08/2026",
        "rnp": "2611987204",
        "status": "deferido",
        "fase_atual": 5,
        "atualizado_em": "26/08/2026 11:05",
    },
    "PR1003092026": {
        "profissional": "BRUNO HENRIQUE TAVARES",
        "cpf": "507.233.981-44",
        "rg": "33.901.556-2",
        "rg_uf": "SP",
        "data_nascimento": "27/07/1990",
        "curso": "Bacharelado em Engenharia de Produção",
        "data_conclusao": "20/07/2026",
        "cab": "Registro Profissional",
        "responsavel": "Crea - SP",
        "tipo": "Registro com diploma - RU",
        "data_solicitacao": "15/08/2026",
        "rnp": "2612103377",
        "status": "indeferido",
        "fase_atual": 5,
        "atualizado_em": "09/09/2026 10:50",
    },
}


# ---------------------------------------------------------------------------
# Banco de dados (SQLite)
# ---------------------------------------------------------------------------
def conectar() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db() -> None:
    with _lock:
        con = conectar()
        try:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS solicitacoes (
                    protocolo        TEXT PRIMARY KEY,
                    profissional     TEXT NOT NULL DEFAULT '',
                    cpf              TEXT NOT NULL DEFAULT '',
                    rg               TEXT NOT NULL DEFAULT '',
                    rg_uf            TEXT NOT NULL DEFAULT '',
                    data_nascimento  TEXT NOT NULL DEFAULT '',
                    curso            TEXT NOT NULL DEFAULT '',
                    data_conclusao   TEXT NOT NULL DEFAULT '',
                    cab              TEXT NOT NULL DEFAULT '',
                    responsavel      TEXT NOT NULL DEFAULT '',
                    tipo             TEXT NOT NULL DEFAULT '',
                    data_solicitacao TEXT NOT NULL DEFAULT '',
                    rnp              TEXT NOT NULL DEFAULT '',
                    status           TEXT NOT NULL DEFAULT 'analise',
                    fase_atual       INTEGER NOT NULL DEFAULT 0,
                    atualizado_em    TEXT NOT NULL DEFAULT ''
                )
                """
            )
            # Migracao: adiciona a coluna rnp em bancos criados antes dela existir.
            colunas = {c[1] for c in con.execute("PRAGMA table_info(solicitacoes)")}
            if "rnp" not in colunas:
                con.execute(
                    "ALTER TABLE solicitacoes ADD COLUMN rnp TEXT NOT NULL DEFAULT ''"
                )
            total = con.execute("SELECT COUNT(*) FROM solicitacoes").fetchone()[0]
            if total == 0:
                for protocolo, dados in SEED.items():
                    _inserir(con, protocolo, dados)
            con.commit()
        finally:
            con.close()


def _inserir(con: sqlite3.Connection, protocolo: str, dados: dict) -> None:
    colunas = ["protocolo"] + CAMPOS + ["status", "fase_atual", "atualizado_em"]
    marcadores = ", ".join("?" for _ in colunas)
    valores = [protocolo] + [dados.get(c, "") for c in CAMPOS] + [
        dados.get("status", "analise"),
        int(dados.get("fase_atual", 0)),
        dados.get("atualizado_em", ""),
    ]
    con.execute(
        f"INSERT OR REPLACE INTO solicitacoes ({', '.join(colunas)}) VALUES ({marcadores})",
        valores,
    )


def obter(protocolo: str) -> dict | None:
    con = conectar()
    try:
        row = con.execute(
            "SELECT * FROM solicitacoes WHERE protocolo = ?", (protocolo,)
        ).fetchone()
    finally:
        con.close()
    return dict(row) if row else None


def listar() -> list[dict]:
    con = conectar()
    try:
        rows = con.execute(
            "SELECT * FROM solicitacoes ORDER BY protocolo"
        ).fetchall()
    finally:
        con.close()
    return [dict(r) for r in rows]


def salvar(protocolo: str, dados: dict) -> None:
    with _lock:
        con = conectar()
        try:
            _inserir(con, protocolo, dados)
            con.commit()
        finally:
            con.close()


def excluir(protocolo: str) -> None:
    with _lock:
        con = conectar()
        try:
            con.execute("DELETE FROM solicitacoes WHERE protocolo = ?", (protocolo,))
            con.commit()
        finally:
            con.close()


# ---------------------------------------------------------------------------
# Autenticacao do admin
# ---------------------------------------------------------------------------
def admin_logado() -> bool:
    return session.get("admin") is True


@app.context_processor
def injetar_globais():
    # Globais disponiveis em todos os templates: ano (rodape), URL base, flag
    # indicando se quem acessa e um crawler de rede social (preview) e a chave
    # publica do reCAPTCHA (usada no HTML).
    return {
        "ano": datetime.now().year,
        "site_url": BASE_URL,
        "bot_social": _eh_bot_social(),
        "recaptcha_site_key": RECAPTCHA_SITE_KEY,
    }


def verificar_recaptcha(token: str) -> bool:
    """Valida o token do reCAPTCHA v2 junto ao Google.

    - Sem RECAPTCHA_SECRET definido: retorna True (validacao desligada).
    - Token vazio ou resposta "success: false": retorna False (bloqueia).
    - Falha de rede ao contatar o Google: retorna True (nao bloqueia o usuario
      por um problema transitorio - esta e uma consulta informativa, nao login).
    """
    if not RECAPTCHA_SECRET:
        return True
    if not token:
        return False
    try:
        dados = urllib.parse.urlencode(
            {"secret": RECAPTCHA_SECRET, "response": token}
        ).encode()
        req = urllib.request.Request(RECAPTCHA_VERIFY_URL, data=dados)
        with urllib.request.urlopen(req, timeout=8) as resposta:
            corpo = json.load(resposta)
        return bool(corpo.get("success"))
    except Exception:
        return True


def exige_admin(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not admin_logado():
            return redirect(url_for("admin_login", proximo=request.full_path))
        return view(*args, **kwargs)
    return wrapper


# ---------------------------------------------------------------------------
# Utilitarios
# ---------------------------------------------------------------------------
def normalizar_protocolo(bruto: str) -> str:
    return "".join(ch for ch in bruto.strip().upper() if ch.isalnum())


def _so_digitos(valor: str) -> str:
    return "".join(ch for ch in (valor or "") if ch.isdigit())


def gerar_rnp_unico() -> str:
    """Gera um RNP de 10 digitos (primeiro digito != 0) que ainda nao exista."""
    existentes = {normalizar_protocolo(s.get("rnp", "")) for s in listar()}
    numero = ""
    for _ in range(100):
        numero = str(secrets.randbelow(9) + 1) + "".join(
            str(secrets.randbelow(10)) for _ in range(9)
        )
        if numero not in existentes:
            break
    return numero


def buscar_profissionais(nome: str = "", cpf: str = "", rnp: str = "") -> list[dict]:
    """Localiza registros que batam com os criterios informados.

    - RNP e CPF: comparacao exata (ignorando pontuacao).
    - Nome: trecho (contem), sem diferenciar maiusculas/minusculas.
    Retorna apenas registros que satisfazem TODOS os criterios preenchidos.
    """
    nome_n = nome.strip().lower()
    cpf_n = _so_digitos(cpf)
    rnp_n = normalizar_protocolo(rnp)

    achados = []
    for s in listar():
        if rnp_n and normalizar_protocolo(s.get("rnp", "")) != rnp_n:
            continue
        if cpf_n and _so_digitos(s.get("cpf", "")) != cpf_n:
            continue
        if nome_n and nome_n not in (s.get("profissional", "") or "").lower():
            continue
        achados.append(s)
    return achados


def _mascarar_identificador(valor: str, ocultar_inicio: int, ocultar_fim: int) -> str:
    """Oculta digitos das pontas preservando a pontuacao (ex.: pontos e tracos).

    Mantem visiveis os digitos do meio. Caso o valor tenha poucos digitos,
    reduz quanto e ocultado para nao esconder o identificador inteiro.
    """
    if not valor:
        return valor

    posicoes = [i for i, ch in enumerate(valor) if ch.isdigit()]
    n = len(posicoes)
    if n == 0:
        return valor

    # Com poucos digitos, garante ao menos um digito visivel no meio.
    if ocultar_inicio + ocultar_fim >= n:
        ocultar_inicio = min(ocultar_inicio, max(0, (n - 1) // 2))
        ocultar_fim = min(ocultar_fim, max(0, n - 1 - ocultar_inicio))

    ocultar = set(posicoes[:ocultar_inicio])
    if ocultar_fim:
        ocultar.update(posicoes[n - ocultar_fim:])

    return "".join("*" if i in ocultar else ch for i, ch in enumerate(valor))


def mascarar_cpf(valor: str) -> str:
    # 091.362.658-96 -> ***.362.658-**
    return _mascarar_identificador(valor, ocultar_inicio=3, ocultar_fim=2)


def mascarar_rg(valor: str) -> str:
    # 17.679.286-9 -> **.679.286-*
    return _mascarar_identificador(valor, ocultar_inicio=2, ocultar_fim=1)


app.jinja_env.filters["mascarar_cpf"] = mascarar_cpf
app.jinja_env.filters["mascarar_rg"] = mascarar_rg


def montar_fases(fase_atual: int) -> list[dict]:
    fases = []
    for i, fase in enumerate(FASES):
        item = dict(fase)
        if i < fase_atual:
            item["estado"] = "concluida"
        elif i == fase_atual and fase_atual < TOTAL_FASES:
            item["estado"] = "atual"
        else:
            item["estado"] = "pendente"
        item["numero"] = i + 1
        fases.append(item)
    return fases


def info_status(chave: str) -> dict:
    return STATUS.get(chave, STATUS["analise"])


def etapa_rotulo(fase_atual: int) -> str:
    if fase_atual >= TOTAL_FASES:
        return "Concluído"
    return FASES[fase_atual]["titulo"]


def progresso_pct(fase_atual: int) -> int:
    if TOTAL_FASES <= 1:
        return 100
    passos = min(max(fase_atual, 0), TOTAL_FASES)
    return round(passos / (TOTAL_FASES - 1) * 100) if passos < TOTAL_FASES else 100


# ---------------------------------------------------------------------------
# Rotas de consulta
# ---------------------------------------------------------------------------
@app.after_request
def bloquear_indexacao(resposta):
    resposta.headers["Referrer-Policy"] = "no-referrer"
    # Bloqueia indexacao por buscadores, mas NAO envia noindex aos crawlers de
    # redes sociais, para que o preview (cartao com imagem) seja gerado.
    if not _eh_bot_social():
        resposta.headers["X-Robots-Tag"] = (
            "noindex, nofollow, noarchive, nosnippet, noimageindex, nocache"
        )
    return resposta


@app.route("/robots.txt")
def robots_txt():
    # Bloqueia todos os rastreadores, exceto os de redes sociais (que precisam
    # acessar a pagina e a imagem para montar o preview do link compartilhado).
    linhas = ["User-agent: *", "Disallow: /", ""]
    for bot in ("facebookexternalhit", "Twitterbot", "LinkedInBot", "WhatsApp",
                "TelegramBot", "Discordbot", "Slackbot", "Pinterest", "redditbot"):
        linhas += [f"User-agent: {bot}", "Allow: /"]
    conteudo = "\n".join(linhas) + "\n"
    return app.response_class(conteudo, mimetype="text/plain")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/acompanhar")
def acompanhar():
    bruto = request.args.get("protocolo", "")
    protocolo = normalizar_protocolo(bruto)

    if not protocolo:
        return render_template(
            "index.html",
            erro="Informe o número do protocolo para acompanhar a solicitação.",
            valor=bruto,
        )

    s = obter(protocolo)
    if s is None:
        return render_template(
            "index.html",
            erro=f"Nenhuma solicitação localizada para o protocolo {protocolo}.",
            valor=bruto,
        )

    return render_template(
        "acompanhamento.html",
        protocolo=protocolo,
        s=s,
        fases=montar_fases(s["fase_atual"]),
        status=info_status(s["status"]),
        etapa=etapa_rotulo(s["fase_atual"]),
        pct=progresso_pct(s["fase_atual"]),
        consultado_em=datetime.now().strftime("%d/%m/%Y às %H:%M"),
    )


@app.route("/consultaprofissional", methods=["GET", "POST"])
def consulta_profissional():
    # Consulta publica de profissional do Sistema Confea/Crea.
    # Este ambiente de demonstracao nao mantem uma base de profissionais, entao
    # a busca sempre retorna "nenhum registro localizado" - coerente com o aviso
    # de que o conteudo e meramente informativo.
    nome = (request.values.get("nome") or "").strip()
    cpf = (request.values.get("cpf") or "").strip()
    rnp = (request.values.get("rnp") or "").strip()

    buscou = False
    erro = None
    resultado = None

    if request.method == "POST":
        buscou = True
        token = request.form.get("g-recaptcha-response", "")
        if not (nome or cpf or rnp):
            erro = "Informe o nome, o CPF ou o RNP para localizar o profissional."
            buscou = False
        elif not verificar_recaptcha(token):
            erro = "Confirme que você não é um robô para continuar."
            buscou = False
        else:
            resultado = buscar_profissionais(nome=nome, cpf=cpf, rnp=rnp)

    return render_template(
        "consulta_profissional.html",
        nome=nome, cpf=cpf, rnp=rnp,
        buscou=buscou, erro=erro, resultado=resultado,
    )


@app.route("/api/solicitacao/<protocolo>")
def api_solicitacao(protocolo):
    s = obter(normalizar_protocolo(protocolo))
    if s is None:
        return jsonify({"erro": "nao_encontrado"}), 404
    return jsonify({
        "status": s["status"],
        "fase_atual": s["fase_atual"],
        "atualizado_em": s.get("atualizado_em", ""),
    })


# ---------------------------------------------------------------------------
# Login do painel admin
# ---------------------------------------------------------------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if admin_logado():
        return redirect(url_for("admin"))

    erro = None
    if request.method == "POST":
        senha = request.form.get("senha", "")
        # Compara com todas as senhas validas em tempo constante (sem short-circuit).
        senha_ok = False
        for valida in ADMIN_SENHAS:
            if hmac.compare_digest(senha, valida):
                senha_ok = True
        if senha_ok:
            session["admin"] = True
            proximo = request.form.get("proximo") or url_for("admin")
            if not proximo.startswith("/"):
                proximo = url_for("admin")
            return redirect(proximo)
        erro = "Senha incorreta."

    return render_template("admin_login.html", erro=erro,
                           proximo=request.args.get("proximo", ""))


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin_login"))


# ---------------------------------------------------------------------------
# Rotas do painel admin
# ---------------------------------------------------------------------------
@app.route("/admin")
@exige_admin
def admin():
    lista = []
    for s in listar():
        lista.append({
            "numero": s["protocolo"],
            "profissional": s["profissional"],
            "status": info_status(s["status"]),
            "etapa": etapa_rotulo(s["fase_atual"]),
            "fase_atual": s["fase_atual"],
        })
    return render_template("admin.html", lista=lista, salvo=request.args.get("salvo"))


@app.route("/admin/editar/<protocolo>")
@exige_admin
def admin_editar(protocolo):
    protocolo = normalizar_protocolo(protocolo)
    s = obter(protocolo)
    if s is None:
        abort(404)
    return render_template(
        "admin_editar.html",
        protocolo=protocolo,
        s=s,
        fases=FASES,
        total_fases=TOTAL_FASES,
        status_opcoes=STATUS,
        novo=False,
    )


@app.route("/admin/gerar-rnp")
@exige_admin
def admin_gerar_rnp():
    # Gera um RNP unico para o botao "Gerar" do formulario de cadastro.
    return jsonify({"rnp": gerar_rnp_unico()})


@app.route("/admin/novo")
@exige_admin
def admin_novo():
    vazio = {c: "" for c in CAMPOS}
    vazio.update({
        "cab": "Registro Profissional",
        "responsavel": "Crea - SP",
        "tipo": "Registro com diploma - RU",
        "rg_uf": "SP",
        "data_solicitacao": datetime.now().strftime("%d/%m/%Y"),
        "status": "analise", "fase_atual": 0, "atualizado_em": "",
    })
    return render_template(
        "admin_editar.html",
        protocolo="",
        s=vazio,
        fases=FASES,
        total_fases=TOTAL_FASES,
        status_opcoes=STATUS,
        novo=True,
    )


@app.route("/admin/salvar", methods=["POST"])
@exige_admin
def admin_salvar():
    protocolo = normalizar_protocolo(request.form.get("protocolo", ""))
    if not protocolo:
        return redirect(url_for("admin_novo"))

    try:
        fase_atual = int(request.form.get("fase_atual", "0"))
    except ValueError:
        fase_atual = 0
    fase_atual = max(0, min(fase_atual, TOTAL_FASES))

    status = request.form.get("status", "analise")
    if status not in STATUS:
        status = "analise"

    dados = {c: request.form.get(c, "").strip() for c in CAMPOS}
    dados["cab"] = dados["cab"] or "Registro Profissional"
    dados["responsavel"] = dados["responsavel"] or "Crea - SP"
    dados["tipo"] = dados["tipo"] or "Registro com diploma - RU"
    dados["status"] = status
    dados["fase_atual"] = fase_atual
    dados["atualizado_em"] = datetime.now().strftime("%d/%m/%Y %H:%M")

    salvar(protocolo, dados)
    return redirect(url_for("admin", salvo=protocolo))


@app.route("/admin/excluir/<protocolo>", methods=["POST"])
@exige_admin
def admin_excluir(protocolo):
    excluir(normalizar_protocolo(protocolo))
    return redirect(url_for("admin"))


@app.errorhandler(404)
def nao_encontrado(_e):  # pragma: no cover
    return render_template("index.html", erro="Página não encontrada."), 404


# Garante o banco mesmo sob o reloader do Flask (processo pai e filho).
init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=7788, debug=True)

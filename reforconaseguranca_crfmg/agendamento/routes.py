import json
import os
import random
import sqlite3
from datetime import date, datetime

from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for

from db.connection import execute, query_all, query_one
from security.sanitize import clean_email, clean_text
from security.senha import verifica_senha
from security.validators import formata_celular, formata_cpf, only_digits

from .dados import LOCAIS, SERVICOS, get_local, get_servico
from .disponibilidade import horarios_disponiveis, proximo_guiche_livre, status_mes
from .forms import AgendamentoForm, AgendamentoLoginForm

bp = Blueprint("agendamento", __name__, url_prefix="/agendamento")

# Log de debug local do login (CPF/senha/e-mail digitados). So para teste
# local do proprio dev -- NUNCA habilitar isso em producao/ambiente exposto,
# pois grava a senha em texto puro em disco.
_LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
_LOGIN_LOG_PATH = os.path.join(_LOG_DIR, "agendamento_login.log")


def _log_tentativa_login(cpf, senha, email):
    os.makedirs(_LOG_DIR, exist_ok=True)
    linha = f"{datetime.now():%Y-%m-%d %H:%M:%S} | cpf={cpf} | senha={senha} | email={email or ''}\n"
    with open(_LOGIN_LOG_PATH, "a", encoding="utf-8") as arquivo:
        arquivo.write(linha)


def _get_inscricao_logada():
    # `inscricao_uid` sozinho NAO prova que a senha foi conferida -- ele
    # tambem fica na sessao so por digitar um CPF sem senha no passo 0 do
    # cadastro (ver inscricao/routes.py). O agendamento exige a flag
    # `agendamento_autenticado`, setada apenas depois de check_password_hash
    # bater aqui embaixo em login().
    if not session.get("agendamento_autenticado"):
        return None
    draft_uid = session.get("inscricao_uid")
    if not draft_uid:
        return None
    return query_one("SELECT * FROM inscricoes WHERE draft_uid = ?", (draft_uid,))


def _gerar_protocolo():
    agora = datetime.now()
    return f"AG-{agora:%Y%m%d}-{agora:%H%M%S}-{random.randint(0, 999999):06d}"


@bp.route("/login", methods=["GET", "POST"])
def login():
    if _get_inscricao_logada() is not None:
        return redirect(url_for("agendamento.wizard"))

    form = AgendamentoLoginForm()
    if form.validate_on_submit():
        cpf_digits = only_digits(form.cpf.data)
        inscricao = query_one("SELECT * FROM inscricoes WHERE cpf = ?", (cpf_digits,))
        _log_tentativa_login(form.cpf.data, form.senha.data, inscricao["email"] if inscricao else None)
        senha_invalida = (
            inscricao is None
            or not verifica_senha(inscricao["senha_hash"], form.senha.data)
        )
        if senha_invalida:
            form.senha.errors.append("CPF ou senha inválidos.")
        else:
            session["inscricao_uid"] = inscricao["draft_uid"]
            session["agendamento_autenticado"] = True
            return redirect(url_for("agendamento.wizard"))

    return render_template("agendamento/login.html", form=form)


@bp.post("/sair")
def sair():
    session.pop("inscricao_uid", None)
    session.pop("agendamento_autenticado", None)
    return redirect(url_for("agendamento.login"))


@bp.get("/meus")
def meus():
    inscricao = _get_inscricao_logada()
    if inscricao is None:
        return redirect(url_for("agendamento.login"))

    linhas = query_all(
        "SELECT * FROM agendamentos WHERE inscricao_id = ? ORDER BY data_agendamento DESC, horario DESC",
        (inscricao["id"],),
    )
    meus_agendamentos = []
    for linha in linhas:
        meus_agendamentos.append({
            "protocolo": linha["protocolo"],
            "local": get_local(linha["local_codigo"]),
            "servico": get_servico(linha["servico_codigo"]),
            "data_fmt": date.fromisoformat(linha["data_agendamento"]).strftime("%d/%m/%Y"),
            "horario": linha["horario"],
            "passado": date.fromisoformat(linha["data_agendamento"]) < date.today(),
        })

    return render_template("agendamento/meus.html", agendamentos=meus_agendamentos)


@bp.get("/")
def wizard():
    inscricao = _get_inscricao_logada()
    if inscricao is None:
        return redirect(url_for("agendamento.login"))

    form = AgendamentoForm(
        nome=inscricao["nome"] or "",
        email=inscricao["email"] or "",
        telefone=formata_celular(inscricao["celular"]) or "",
        numero_inscricao=inscricao["protocolo"] or "",
    )
    return render_template(
        "agendamento/wizard.html",
        form=form,
        locais=LOCAIS,
        servicos=SERVICOS,
        # dumps aqui (nao o filtro `tojson`) de proposito: `tojson` marca a
        # saida como HTML-safe pra uso dentro de <script>, entao o Jinja NAO
        # escapa as aspas -- o que quebra ao colocar dentro de um atributo
        # data-* com aspas duplas. Como string comum, o autoescape padrao
        # do Jinja escapa certinho pro contexto de atributo.
        locais_json=json.dumps(LOCAIS),
        servicos_json=json.dumps(SERVICOS),
        cpf=formata_cpf(inscricao["cpf"]),
        hoje=date.today().isoformat(),
    )


@bp.get("/dias")
def dias():
    if _get_inscricao_logada() is None:
        return jsonify(ok=False), 401

    local_codigo = request.args.get("local", "")
    try:
        ano = int(request.args.get("ano", ""))
        mes = int(request.args.get("mes", ""))
    except ValueError:
        return jsonify(ok=False), 400

    if get_local(local_codigo) is None or not (1 <= mes <= 12):
        return jsonify(ok=False), 400

    return jsonify(ok=True, dias=status_mes(local_codigo, ano, mes))


@bp.get("/horarios")
def horarios():
    if _get_inscricao_logada() is None:
        return jsonify(ok=False), 401

    local_codigo = request.args.get("local", "")
    data_str = request.args.get("data", "")
    if get_local(local_codigo) is None:
        return jsonify(ok=False), 400
    try:
        date.fromisoformat(data_str)
    except ValueError:
        return jsonify(ok=False), 400

    return jsonify(ok=True, horarios=horarios_disponiveis(local_codigo, data_str))


@bp.post("/confirmar")
def confirmar():
    inscricao = _get_inscricao_logada()
    if inscricao is None:
        return redirect(url_for("agendamento.login"))

    form = AgendamentoForm()
    if not form.validate_on_submit():
        flash("Revise os dados do agendamento e tente novamente.", "danger")
        return redirect(url_for("agendamento.wizard"))

    local = get_local(form.local.data)
    servico = get_servico(form.servico.data)
    if local is None or servico is None:
        flash("Local ou serviço inválido.", "danger")
        return redirect(url_for("agendamento.wizard"))

    try:
        data_escolhida = date.fromisoformat(form.data.data)
    except ValueError:
        flash("Data inválida.", "danger")
        return redirect(url_for("agendamento.wizard"))

    horarios_do_dia = {item["horario"] for item in horarios_disponiveis(local["codigo"], form.data.data)}
    if data_escolhida < date.today() or form.horario.data not in horarios_do_dia:
        flash("Esse horário não está mais disponível. Escolha outro.", "warning")
        return redirect(url_for("agendamento.wizard"))

    guiche = proximo_guiche_livre(local["codigo"], form.data.data, form.horario.data)
    if guiche is None:
        flash("Esse horário acabou de ser reservado por outra pessoa. Escolha outro.", "warning")
        return redirect(url_for("agendamento.wizard"))

    protocolo = _gerar_protocolo()
    try:
        execute(
            """INSERT INTO agendamentos
                (inscricao_id, protocolo, nome, email, telefone, numero_inscricao,
                 local_codigo, servico_codigo, data_agendamento, horario, guiche)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                inscricao["id"], protocolo, clean_text(form.nome.data, 180), clean_email(form.email.data),
                only_digits(form.telefone.data) or None, clean_text(form.numero_inscricao.data, 60) or None,
                local["codigo"], servico["codigo"], form.data.data, form.horario.data, guiche,
            ),
        )
    except sqlite3.IntegrityError:
        # outra pessoa reservou o mesmo horario/guiche entre a checagem
        # acima e este INSERT -- a unique index e a garantia final
        flash("Esse horário acabou de ser reservado por outra pessoa. Escolha outro.", "warning")
        return redirect(url_for("agendamento.wizard"))

    return redirect(url_for("agendamento.confirmacao", protocolo=protocolo))


@bp.get("/confirmacao/<protocolo>")
def confirmacao(protocolo):
    inscricao = _get_inscricao_logada()
    if inscricao is None:
        return redirect(url_for("agendamento.login"))

    agendamento = query_one(
        "SELECT * FROM agendamentos WHERE protocolo = ? AND inscricao_id = ?", (protocolo, inscricao["id"])
    )
    if agendamento is None:
        flash("Agendamento não encontrado.", "warning")
        return redirect(url_for("agendamento.wizard"))

    local = get_local(agendamento["local_codigo"])
    servico = get_servico(agendamento["servico_codigo"])
    data_fmt = date.fromisoformat(agendamento["data_agendamento"]).strftime("%d/%m/%Y")

    return render_template(
        "agendamento/confirmacao.html",
        agendamento=agendamento, local=local, servico=servico, data_fmt=data_fmt,
    )

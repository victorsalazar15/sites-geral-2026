from datetime import date

from flask import Blueprint, redirect, render_template, session, url_for

from agendamento.forms import AgendamentoLoginForm
from db.connection import query_all, query_one
from security.senha import verifica_senha
from security.validators import only_digits

bp = Blueprint("restrito", __name__)


@bp.context_processor
def _injeta_ano_atual():
    return {"ano_atual": date.today().year}

# Area de "Empresas" ainda nao existe neste sistema (so ha cadastro de
# Farmaceutico/Tecnico pessoa fisica) -- aponta pro sistema restrito ja
# existente ate essa area ser migrada pra ca.
EMPRESA_URL = "https://restrito.crfmg.org.br/"


def _get_inscricao_restrita():
    # Mesmo raciocinio do agendamento (ver agendamento/routes.py): a flag
    # `restrito_autenticado` so e setada depois de conferir a senha aqui
    # embaixo -- `inscricao_uid` sozinho nao prova isso (pode ter vindo so
    # de um rascunho de inscricao sem senha conferida).
    if not session.get("restrito_autenticado"):
        return None
    draft_uid = session.get("inscricao_uid")
    if not draft_uid:
        return None
    return query_one("SELECT * FROM inscricoes WHERE draft_uid = ? AND concluida = 1", (draft_uid,))


@bp.get("/restrito")
def selecionar():
    if _get_inscricao_restrita() is not None:
        return redirect(url_for("restrito.painel"))
    return render_template("restrito/selecionar.html", empresa_url=EMPRESA_URL)


@bp.route("/restrito/login", methods=["GET", "POST"])
def login():
    if _get_inscricao_restrita() is not None:
        return redirect(url_for("restrito.painel"))

    form = AgendamentoLoginForm()
    if form.validate_on_submit():
        cpf_digits = only_digits(form.cpf.data)
        inscricao = query_one("SELECT * FROM inscricoes WHERE cpf = ?", (cpf_digits,))
        senha_invalida = inscricao is None or not verifica_senha(inscricao["senha_hash"], form.senha.data)
        if senha_invalida:
            form.senha.errors.append("CPF ou senha inválidos.")
        elif not inscricao["concluida"]:
            form.senha.errors.append(
                "Sua inscrição ainda não foi concluída. Finalize seu cadastro para acessar a área restrita."
            )
        else:
            session["inscricao_uid"] = inscricao["draft_uid"]
            session["restrito_autenticado"] = True
            return redirect(url_for("restrito.painel"))

    return render_template("restrito/login.html", form=form)


@bp.post("/restrito/sair")
def sair():
    session.pop("inscricao_uid", None)
    session.pop("restrito_autenticado", None)
    return redirect(url_for("restrito.selecionar"))


@bp.get("/pf/restrito")
def painel():
    inscricao = _get_inscricao_restrita()
    if inscricao is None:
        return redirect(url_for("restrito.login"))

    andamentos = query_all(
        "SELECT * FROM andamentos WHERE inscricao_id = ? ORDER BY id", (inscricao["id"],)
    )
    total_etapas = len(andamentos)
    etapas_concluidas = sum(1 for item in andamentos if item["concluido"])

    return render_template(
        "restrito/painel.html",
        nome=inscricao["nome"],
        crfmg_numero=inscricao["inscricao_crfmg"],
        tipo_label="Farmacêutico" if inscricao["tipo_inscricao"] == "farmaceutico" else "Técnico",
        andamentos=andamentos,
        total_etapas=total_etapas,
        etapas_concluidas=etapas_concluidas,
    )

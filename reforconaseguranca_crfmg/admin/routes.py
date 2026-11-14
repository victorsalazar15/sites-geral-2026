import hmac
from datetime import date
from pathlib import Path

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

from agendamento.dados import get_local, get_servico
from db.connection import execute, query_all, query_one
from extensions import limiter
from security.sanitize import clean_text
from security.validators import formata_cpf, only_digits

from .forms import AdminLoginForm, NovoAndamentoForm, ProtocoloForm, SituacaoForm

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.before_request
def _protege_admin():
    if request.endpoint == "admin.login":
        return None
    if not session.get("is_admin"):
        return redirect(url_for("admin.login"))
    return None


def _get_inscricao_concluida(inscricao_id):
    return query_one("SELECT * FROM inscricoes WHERE id = ? AND concluida = 1", (inscricao_id,))


def _fmt_data(value):
    if not value:
        return None
    return date.fromisoformat(value).strftime("%d/%m/%Y")


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def login():
    if session.get("is_admin"):
        return redirect(url_for("admin.dashboard"))

    form = AdminLoginForm()
    if form.validate_on_submit():
        senha_configurada = current_app.config.get("ADMIN_PASSWORD")
        if senha_configurada and hmac.compare_digest(form.senha.data, senha_configurada):
            session["is_admin"] = True
            return redirect(url_for("admin.dashboard"))
        form.senha.errors.append("Senha inválida.")

    return render_template("admin/login.html", form=form)


@bp.post("/logout")
def logout():
    session.pop("is_admin", None)
    return redirect(url_for("admin.login"))


_SELECT_DASHBOARD = """
    SELECT i.*,
        (SELECT texto FROM andamentos a WHERE a.inscricao_id = i.id AND a.concluido = 0
         ORDER BY a.id DESC LIMIT 1) AS andamento_atual
    FROM inscricoes i
    WHERE i.concluida = 1
"""


@bp.get("/")
def dashboard():
    busca = clean_text(request.args.get("q", ""), 180)
    if busca:
        termo_nome = f"%{busca}%"
        termo_cpf = f"%{only_digits(busca)}%"
        inscricoes = query_all(
            _SELECT_DASHBOARD + " AND (i.nome LIKE ? OR i.cpf LIKE ?) ORDER BY i.atualizada_em DESC",
            (termo_nome, termo_cpf),
        )
    else:
        inscricoes = query_all(_SELECT_DASHBOARD + " ORDER BY i.atualizada_em DESC")

    inscricoes = [dict(linha, cpf_formatado=formata_cpf(linha["cpf"])) for linha in inscricoes]
    return render_template("admin/dashboard.html", inscricoes=inscricoes, busca=busca)


@bp.get("/agendamentos")
def agendamentos():
    busca = clean_text(request.args.get("q", ""), 180)
    if busca:
        termo = f"%{busca}%"
        linhas = query_all(
            """SELECT * FROM agendamentos
               WHERE nome LIKE ? OR protocolo LIKE ? OR numero_inscricao LIKE ?
               ORDER BY data_agendamento DESC, horario DESC""",
            (termo, termo, termo),
        )
    else:
        linhas = query_all(
            "SELECT * FROM agendamentos ORDER BY data_agendamento DESC, horario DESC"
        )

    agendamentos = []
    for linha in linhas:
        local = get_local(linha["local_codigo"])
        servico = get_servico(linha["servico_codigo"])
        agendamentos.append(dict(
            linha,
            local_nome=local["nome"] if local else linha["local_codigo"],
            servico_nome=servico["nome"] if servico else linha["servico_codigo"],
            data_fmt=_fmt_data(linha["data_agendamento"]),
        ))

    return render_template("admin/agendamentos.html", agendamentos=agendamentos, busca=busca)


@bp.get("/inscricao/<int:inscricao_id>")
def detalhe(inscricao_id):
    inscricao = _get_inscricao_concluida(inscricao_id)
    if inscricao is None:
        flash("Inscrição não encontrada.", "warning")
        return redirect(url_for("admin.dashboard"))

    endereco = query_one("SELECT * FROM enderecos WHERE inscricao_id = ?", (inscricao_id,))
    escolaridade = query_one("SELECT * FROM escolaridade WHERE inscricao_id = ?", (inscricao_id,))
    uploads = query_all("SELECT * FROM uploads WHERE inscricao_id = ? ORDER BY criado_em", (inscricao_id,))
    andamentos = query_all("SELECT * FROM andamentos WHERE inscricao_id = ? ORDER BY id", (inscricao_id,))
    etapa_aberta = any(not a["concluido"] for a in andamentos)
    ultimo_andamento_id = andamentos[-1]["id"] if andamentos else None

    inscricao = dict(
        inscricao,
        cpf_formatado=formata_cpf(inscricao["cpf"]),
        data_nascimento_fmt=_fmt_data(inscricao["data_nascimento"]),
        identidade_data_emissao_fmt=_fmt_data(inscricao["identidade_data_emissao"]),
    )
    if escolaridade:
        escolaridade = dict(escolaridade, data_colacao_grau_fmt=_fmt_data(escolaridade["data_colacao_grau"]))

    return render_template(
        "admin/detalhe.html",
        inscricao=inscricao,
        endereco=endereco,
        escolaridade=escolaridade,
        uploads=uploads,
        andamentos=andamentos,
        etapa_aberta=etapa_aberta,
        ultimo_andamento_id=ultimo_andamento_id,
        novo_form=NovoAndamentoForm(),
        situacao_form=SituacaoForm(situacao=inscricao["situacao"]),
        protocolo_form=ProtocoloForm(
            protocolo=inscricao["protocolo"],
            inscricao_crfmg=inscricao["inscricao_crfmg"],
            prazo_estimado_dias=inscricao["prazo_estimado_dias"],
        ),
    )


@bp.post("/inscricao/<int:inscricao_id>/andamento/confirmar/<int:andamento_id>")
def confirmar_andamento(inscricao_id, andamento_id):
    if _get_inscricao_concluida(inscricao_id) is None:
        return redirect(url_for("admin.dashboard"))

    execute(
        """UPDATE andamentos SET concluido = 1, concluido_em = datetime('now')
           WHERE id = ? AND inscricao_id = ? AND concluido = 0""",
        (andamento_id, inscricao_id),
    )
    return redirect(url_for("admin.detalhe", inscricao_id=inscricao_id))


@bp.post("/inscricao/<int:inscricao_id>/andamento/desconfirmar/<int:andamento_id>")
def desconfirmar_andamento(inscricao_id, andamento_id):
    if _get_inscricao_concluida(inscricao_id) is None:
        return redirect(url_for("admin.dashboard"))

    ultimo = query_one(
        "SELECT id FROM andamentos WHERE inscricao_id = ? ORDER BY id DESC LIMIT 1", (inscricao_id,)
    )
    if ultimo is None or ultimo["id"] != andamento_id:
        flash("Só é possível desfazer a etapa mais recente.", "warning")
        return redirect(url_for("admin.detalhe", inscricao_id=inscricao_id))

    execute(
        "UPDATE andamentos SET concluido = 0, concluido_em = NULL WHERE id = ? AND inscricao_id = ?",
        (andamento_id, inscricao_id),
    )
    return redirect(url_for("admin.detalhe", inscricao_id=inscricao_id))


@bp.post("/inscricao/<int:inscricao_id>/andamento/editar/<int:andamento_id>")
def editar_andamento(inscricao_id, andamento_id):
    if _get_inscricao_concluida(inscricao_id) is None:
        return redirect(url_for("admin.dashboard"))

    form = NovoAndamentoForm()
    if form.validate_on_submit():
        execute(
            "UPDATE andamentos SET texto = ? WHERE id = ? AND inscricao_id = ?",
            (clean_text(form.texto.data, 280), andamento_id, inscricao_id),
        )
        flash("Etapa atualizada.", "success")
    return redirect(url_for("admin.detalhe", inscricao_id=inscricao_id))


@bp.post("/inscricao/<int:inscricao_id>/andamento/novo")
def novo_andamento(inscricao_id):
    if _get_inscricao_concluida(inscricao_id) is None:
        return redirect(url_for("admin.dashboard"))

    aberto = query_one("SELECT id FROM andamentos WHERE inscricao_id = ? AND concluido = 0", (inscricao_id,))
    if aberto is not None:
        flash("Confirme a etapa atual antes de adicionar a próxima.", "warning")
        return redirect(url_for("admin.detalhe", inscricao_id=inscricao_id))

    form = NovoAndamentoForm()
    if form.validate_on_submit():
        execute(
            "INSERT INTO andamentos (inscricao_id, texto) VALUES (?, ?)",
            (inscricao_id, clean_text(form.texto.data, 280)),
        )
    return redirect(url_for("admin.detalhe", inscricao_id=inscricao_id))


@bp.post("/inscricao/<int:inscricao_id>/situacao")
def atualizar_situacao(inscricao_id):
    if _get_inscricao_concluida(inscricao_id) is None:
        return redirect(url_for("admin.dashboard"))

    form = SituacaoForm()
    if form.validate_on_submit():
        execute(
            "UPDATE inscricoes SET situacao = ?, atualizada_em = datetime('now') WHERE id = ?",
            (form.situacao.data, inscricao_id),
        )
        flash("Situação atualizada.", "success")
    return redirect(url_for("admin.detalhe", inscricao_id=inscricao_id))


@bp.post("/inscricao/<int:inscricao_id>/protocolo")
def atualizar_protocolo(inscricao_id):
    if _get_inscricao_concluida(inscricao_id) is None:
        return redirect(url_for("admin.dashboard"))

    form = ProtocoloForm()
    if form.validate_on_submit():
        protocolo = clean_text(form.protocolo.data, 60) or None
        inscricao_crfmg = clean_text(form.inscricao_crfmg.data, 60) or None
        execute(
            """UPDATE inscricoes SET protocolo = ?, inscricao_crfmg = ?, prazo_estimado_dias = ?,
               atualizada_em = datetime('now') WHERE id = ?""",
            (protocolo, inscricao_crfmg, form.prazo_estimado_dias.data, inscricao_id),
        )
        flash("Protocolo, inscrição CRF-MG e prazo atualizados.", "success")
    return redirect(url_for("admin.detalhe", inscricao_id=inscricao_id))


@bp.get("/inscricao/<int:inscricao_id>/download/<int:upload_id>")
def download(inscricao_id, upload_id):
    upload = query_one("SELECT * FROM uploads WHERE id = ? AND inscricao_id = ?", (upload_id, inscricao_id))
    if upload is None:
        flash("Arquivo não encontrado.", "warning")
        return redirect(url_for("admin.detalhe", inscricao_id=inscricao_id))

    caminho = Path(current_app.config["UPLOAD_DIR"]) / str(inscricao_id) / upload["nome_armazenado"]
    if not caminho.exists():
        flash("Arquivo não encontrado no servidor.", "warning")
        return redirect(url_for("admin.detalhe", inscricao_id=inscricao_id))

    return send_file(
        caminho, mimetype=upload["content_type"], as_attachment=True, download_name=upload["nome_original"]
    )


@bp.get("/logs")
def logs():
    caminho = Path(current_app.root_path) / "logs" / "agendamento_login.log"
    if caminho.exists():
        conteudo = caminho.read_text(encoding="utf-8")
    else:
        conteudo = "(arquivo de log ainda não foi criado)"
    return render_template("admin/logs.html", conteudo=conteudo)

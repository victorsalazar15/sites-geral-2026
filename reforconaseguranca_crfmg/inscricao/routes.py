import random
import uuid
from datetime import date, datetime
from pathlib import Path

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from db.connection import execute, query_all, query_one
from security.sanitize import clean_email, clean_text
from security.senha import verifica_senha
from security.uploads import UploadInvalido, valida_e_salva_upload
from security.validators import formata_celular, formata_cpf, only_digits

from .cep import busca_cep
from .forms import (
    FORMAS_INGRESSO,
    AnexosForm,
    LoginForm,
    Passo00Form,
    Passo01Form,
    Passo02Form,
    Passo03Form,
    Passo04Form,
    Passo05Form,
)

bp = Blueprint("inscricao", __name__, url_prefix="/servicos/pf/inscricao")

PASSO_ENDPOINT = {
    1: "inscricao.passo01",
    2: "inscricao.passo02",
    3: "inscricao.passo03",
    4: "inscricao.passo04",
    5: "inscricao.passo05",
    6: "inscricao.anexos",
}

# categorias exigidas na pagina de anexos (a categoria "outros" e opcional e
# nao entra na contagem "X de 6 anexados")
DOCUMENTOS_OBRIGATORIOS = ["rg_frente", "rg_verso", "cpf", "titulo_eleitor", "diploma", "historico"]

# nome do campo do AnexosForm -> tipo_documento gravado no banco
CAMPO_PARA_TIPO_DOCUMENTO = {
    "rg_frente": "rg_frente",
    "rg_verso": "rg_verso",
    "cpf_arquivo": "cpf",
    "titulo_eleitor": "titulo_eleitor",
    "diploma": "diploma",
    "historico": "historico",
    "outros": "outros",
}
CAMPOS_MULTIPLOS = {"diploma", "historico", "outros"}

# metadados exibidos na pagina de anexos, na mesma ordem dos cards do site original
DOCUMENTOS_META = [
    {"campo": "rg_frente", "tipo": "rg_frente", "label": "RG - Frente", "obrigatorio": True, "multiplo": False, "icone": "fa-id-card"},
    {"campo": "rg_verso", "tipo": "rg_verso", "label": "RG - Verso", "obrigatorio": True, "multiplo": False, "icone": "fa-id-card"},
    {"campo": "cpf_arquivo", "tipo": "cpf", "label": "CPF", "obrigatorio": True, "multiplo": False, "icone": "fa-address-card"},
    {"campo": "titulo_eleitor", "tipo": "titulo_eleitor", "label": "Título de Eleitor", "obrigatorio": True, "multiplo": False, "icone": "fa-file-lines"},
    {"campo": "diploma", "tipo": "diploma", "label": "Diploma de Graduação OU Declaração de Colação de Grau", "obrigatorio": True, "multiplo": True, "icone": "fa-graduation-cap"},
    {"campo": "historico", "tipo": "historico", "label": "Histórico Graduação", "obrigatorio": True, "multiplo": True, "icone": "fa-file-lines"},
    {"campo": "outros", "tipo": "outros", "label": "Outros", "obrigatorio": False, "multiplo": True, "icone": "fa-paperclip"},
]

TIPO_DOCUMENTO_LABEL = {item["tipo"]: item["label"] for item in DOCUMENTOS_META}
FORMA_INGRESSO_LABEL = dict(FORMAS_INGRESSO)


def _get_draft():
    draft_uid = session.get("inscricao_uid")
    if not draft_uid:
        return None
    # placeholder unico em toda a query -- nunca concatenar draft_uid na string SQL
    return query_one("SELECT * FROM inscricoes WHERE draft_uid = ? AND concluida = 0", (draft_uid,))


def _require_draft(passo_minimo):
    draft = _get_draft()
    if draft is None:
        flash("Informe seu CPF para iniciar a inscrição.", "warning")
        return None, redirect(url_for("inscricao.passo00"))
    if passo_minimo > draft["passo_atual"]:
        flash("Complete a etapa anterior antes de continuar.", "warning")
        return None, redirect(url_for(PASSO_ENDPOINT[draft["passo_atual"]]))
    return draft, None


def _parse_date(value):
    if not value:
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)


def _gerar_protocolo():
    agora = datetime.now()
    return f"PF-{agora:%Y%m%d}-{agora:%H%M%S}-{random.randint(0, 999999):06d}"


def _avanca_passo(inscricao_id, passo_atual_novo):
    execute(
        "UPDATE inscricoes SET passo_atual = MAX(passo_atual, ?), atualizada_em = datetime('now') WHERE id = ?",
        (passo_atual_novo, inscricao_id),
    )


@bp.get("/passo-00")
def passo00():
    form = Passo00Form()
    return render_template("inscricao/passo_00.html", form=form)


@bp.post("/passo-00")
def passo00_post():
    form = Passo00Form()
    if not form.validate_on_submit():
        return render_template("inscricao/passo_00.html", form=form), 400

    cpf_digits = only_digits(form.cpf.data)
    existente = query_one("SELECT * FROM inscricoes WHERE cpf = ?", (cpf_digits,))

    if existente is not None:
        if existente["senha_hash"]:
            # ja existe uma senha cadastrada -- exige autenticacao antes de
            # retomar o rascunho ou ver o status da inscricao ja concluida
            # (nao deixamos qualquer um que descubra/adivinhe o CPF acessar
            # dados pessoais ja preenchidos)
            return redirect(url_for("inscricao.login", cpf=cpf_digits))
        if existente["concluida"]:
            # concluida sem senha nao deveria acontecer (a senha e definida
            # no passo 1, antes de chegar a concluida=1) -- bloqueia por
            # seguranca em vez de deixar retomar sem autenticacao
            form.cpf.errors.append("Este CPF já possui uma inscrição concluída.")
            return render_template("inscricao/passo_00.html", form=form), 400
        # ainda nao chegou a definir senha -- pode retomar direto
        session["inscricao_uid"] = existente["draft_uid"]
        return redirect(url_for(PASSO_ENDPOINT[existente["passo_atual"]]))

    draft_uid = uuid.uuid4().hex
    execute(
        "INSERT INTO inscricoes (draft_uid, cpf, tipo_inscricao, passo_atual) VALUES (?, ?, ?, 1)",
        (draft_uid, cpf_digits, form.tipo_inscricao.data),
    )
    session["inscricao_uid"] = draft_uid
    return redirect(url_for("inscricao.passo01"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    cpf_digits = only_digits(request.values.get("cpf", ""))
    if not cpf_digits:
        return redirect(url_for("inscricao.passo00"))

    draft = query_one("SELECT * FROM inscricoes WHERE cpf = ?", (cpf_digits,))
    if draft is None or not draft["senha_hash"]:
        # nao ha inscricao com senha para este CPF -- nao ha o que autenticar aqui
        return redirect(url_for("inscricao.passo00"))

    form = LoginForm()
    if form.validate_on_submit():
        if verifica_senha(draft["senha_hash"], form.senha.data):
            session["inscricao_uid"] = draft["draft_uid"]
            if draft["concluida"]:
                return redirect(url_for("inscricao.status"))
            return redirect(url_for(PASSO_ENDPOINT[draft["passo_atual"]]))
        form.senha.errors.append("CPF ou senha inválidos.")

    return render_template("inscricao/login.html", form=form, cpf=formata_cpf(cpf_digits))


@bp.get("/senha-esquecida")
def senha_esquecida():
    return render_template("inscricao/senha_esquecida.html")


@bp.route("/passo-01", methods=["GET", "POST"])
def passo01():
    draft, resp = _require_draft(1)
    if resp:
        return resp

    if request.method == "GET":
        prefill = dict(draft)
        prefill["data_nascimento"] = _parse_date(prefill.get("data_nascimento"))
        prefill["identidade_data_emissao"] = _parse_date(prefill.get("identidade_data_emissao"))
        form = Passo01Form(data=prefill)
    else:
        form = Passo01Form()

    if form.validate_on_submit():
        senha_hash = draft["senha_hash"]
        if form.senha.data:
            senha_hash = generate_password_hash(form.senha.data)

        execute(
            """UPDATE inscricoes SET
                nome = ?, data_nascimento = ?, sexo = ?, nacionalidade = ?,
                uf_naturalidade = ?, naturalidade = ?, passaporte = ?, pais_origem = ?,
                naturalidade_estrangeira = ?, identidade_rg = ?, identidade_data_emissao = ?,
                uf_identidade = ?, orgao_emissor = ?, estado_civil = ?, tipo_sanguineo = ?,
                certificado_militar = ?, titulo_eleitoral = ?, titulo_eleitoral_zona = ?,
                titulo_eleitoral_secao = ?, uf_titulo_eleitoral = ?, nome_mae = ?, nome_pai = ?,
                email = ?, celular = ?, telefone = ?, senha_hash = ?, atualizada_em = datetime('now')
                WHERE id = ?""",
            (
                clean_text(form.nome.data, 180), str(form.data_nascimento.data), form.sexo.data, form.nacionalidade.data,
                form.uf_naturalidade.data or None, form.naturalidade.data or None,
                clean_text(form.passaporte.data, 30), clean_text(form.pais_origem.data, 80),
                clean_text(form.naturalidade_estrangeira.data, 120),
                clean_text(form.identidade_rg.data, 20),
                str(form.identidade_data_emissao.data) if form.identidade_data_emissao.data else None,
                form.uf_identidade.data or None, form.orgao_emissor.data or None,
                form.estado_civil.data, form.tipo_sanguineo.data,
                clean_text(form.certificado_militar.data, 30), clean_text(form.titulo_eleitoral.data, 12),
                clean_text(form.titulo_eleitoral_zona.data, 3), clean_text(form.titulo_eleitoral_secao.data, 4),
                form.uf_titulo_eleitoral.data or None,
                clean_text(form.nome_mae.data, 180), clean_text(form.nome_pai.data, 180),
                clean_email(form.email.data), only_digits(form.celular.data), only_digits(form.telefone.data),
                senha_hash, draft["id"],
            ),
        )
        _avanca_passo(draft["id"], 2)
        return redirect(url_for("inscricao.passo02"))

    return render_template("inscricao/passo_01.html", form=form, cpf=draft["cpf"])


@bp.route("/passo-02", methods=["GET", "POST"])
def passo02():
    draft, resp = _require_draft(2)
    if resp:
        return resp

    endereco = query_one("SELECT * FROM enderecos WHERE inscricao_id = ?", (draft["id"],))
    form = Passo02Form(data=dict(endereco)) if (request.method == "GET" and endereco) else Passo02Form()

    if form.validate_on_submit():
        params = (
            clean_text(form.cep.data, 9), clean_text(form.logradouro.data, 180), clean_text(form.numero.data, 10),
            clean_text(form.complemento.data, 120), clean_text(form.bairro.data, 120), form.cidade.data,
            form.uf.data, draft["id"],
        )
        if endereco:
            execute(
                "UPDATE enderecos SET cep=?, logradouro=?, numero=?, complemento=?, bairro=?, cidade=?, uf=? WHERE inscricao_id=?",
                params,
            )
        else:
            execute(
                "INSERT INTO enderecos (cep, logradouro, numero, complemento, bairro, cidade, uf, inscricao_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                params,
            )
        _avanca_passo(draft["id"], 3)
        return redirect(url_for("inscricao.passo03"))

    return render_template("inscricao/passo_02.html", form=form)


@bp.get("/cep/<cep>")
def buscar_cep(cep):
    resultado = busca_cep(cep)
    if resultado is None:
        return jsonify(ok=False), 404
    return jsonify(ok=True, **resultado)


@bp.route("/passo-03", methods=["GET", "POST"])
def passo03():
    draft, resp = _require_draft(3)
    if resp:
        return resp

    dados = query_one("SELECT * FROM dados_inscricao WHERE inscricao_id = ?", (draft["id"],))
    form = Passo03Form(data=dict(dados)) if (request.method == "GET" and dados) else Passo03Form()

    if form.validate_on_submit():
        params = (form.forma_ingresso.data, draft["id"])
        if dados:
            execute("UPDATE dados_inscricao SET forma_ingresso=? WHERE inscricao_id=?", params)
        else:
            execute("INSERT INTO dados_inscricao (forma_ingresso, inscricao_id) VALUES (?, ?)", params)
        _avanca_passo(draft["id"], 4)
        return redirect(url_for("inscricao.passo04"))

    return render_template("inscricao/passo_03.html", form=form)


@bp.route("/passo-04", methods=["GET", "POST"])
def passo04():
    draft, resp = _require_draft(4)
    if resp:
        return resp

    escolaridade = query_one("SELECT * FROM escolaridade WHERE inscricao_id = ?", (draft["id"],))
    if request.method == "GET" and escolaridade:
        prefill = dict(escolaridade)
        prefill["data_colacao_grau"] = _parse_date(prefill.get("data_colacao_grau"))
        form = Passo04Form(data=prefill)
    else:
        form = Passo04Form()

    if form.validate_on_submit():
        params = (
            clean_text(form.instituicao.data, 180), str(form.data_colacao_grau.data),
            form.uf_instituicao.data, form.cidade_instituicao.data, draft["id"],
        )
        if escolaridade:
            execute(
                "UPDATE escolaridade SET instituicao=?, data_colacao_grau=?, uf_instituicao=?, cidade_instituicao=? WHERE inscricao_id=?",
                params,
            )
        else:
            execute(
                "INSERT INTO escolaridade (instituicao, data_colacao_grau, uf_instituicao, cidade_instituicao, inscricao_id) VALUES (?, ?, ?, ?, ?)",
                params,
            )
        _avanca_passo(draft["id"], 5)
        return redirect(url_for("inscricao.passo05"))

    return render_template("inscricao/passo_04.html", form=form)


@bp.route("/passo-05", methods=["GET", "POST"])
def passo05():
    draft, resp = _require_draft(5)
    if resp:
        return resp

    form = Passo05Form()
    if form.validate_on_submit():
        execute(
            """INSERT INTO termos_aceite (inscricao_id, aceite_veracidade, aceite_responsabilidade, aceito_em, ip_origem)
               VALUES (?, 1, 1, datetime('now'), ?)
               ON CONFLICT (inscricao_id) DO UPDATE SET
                   aceite_veracidade = 1, aceite_responsabilidade = 1,
                   aceito_em = datetime('now'), ip_origem = excluded.ip_origem""",
            (draft["id"], request.remote_addr),
        )
        _avanca_passo(draft["id"], 6)
        return redirect(url_for("inscricao.anexos"))

    return render_template("inscricao/passo_05.html", form=form)


def _uploads_por_tipo(inscricao_id):
    linhas = query_all("SELECT * FROM uploads WHERE inscricao_id = ? ORDER BY criado_em", (inscricao_id,))
    por_tipo = {}
    for linha in linhas:
        por_tipo.setdefault(linha["tipo_documento"], []).append(linha)
    return por_tipo


def _remove_validador_obrigatorio(campo):
    campo.validators = [v for v in campo.validators if v.__class__.__name__ != "FileRequired"]


@bp.route("/anexos", methods=["GET", "POST"])
def anexos():
    draft, resp = _require_draft(6)
    if resp:
        return resp

    uploads_por_tipo = _uploads_por_tipo(draft["id"])
    form = AnexosForm()

    for campo_nome, tipo_documento in CAMPO_PARA_TIPO_DOCUMENTO.items():
        if uploads_por_tipo.get(tipo_documento):
            _remove_validador_obrigatorio(getattr(form, campo_nome))

    if request.method == "POST" and form.validate_on_submit():
        try:
            for campo_nome, tipo_documento in CAMPO_PARA_TIPO_DOCUMENTO.items():
                campo = getattr(form, campo_nome)
                arquivos = (campo.data if campo_nome in CAMPOS_MULTIPLOS else [campo.data]) or []
                for arquivo in arquivos:
                    _salva_upload(draft["id"], tipo_documento, arquivo)
        except UploadInvalido as exc:
            flash(str(exc), "danger")
            uploads_por_tipo = _uploads_por_tipo(draft["id"])
            return render_template(
                "inscricao/anexos.html", form=form, uploads_por_tipo=uploads_por_tipo, documentos=DOCUMENTOS_META,
                total_obrigatorios=len(DOCUMENTOS_OBRIGATORIOS),
                enviados_obrigatorios=sum(1 for t in DOCUMENTOS_OBRIGATORIOS if uploads_por_tipo.get(t)),
            ), 400

        uploads_por_tipo = _uploads_por_tipo(draft["id"])
        faltando = [tipo for tipo in DOCUMENTOS_OBRIGATORIOS if not uploads_por_tipo.get(tipo)]
        if faltando:
            flash("Ainda faltam documentos obrigatórios para enviar a solicitação.", "warning")
        else:
            execute(
                """UPDATE inscricoes SET concluida = 1, atualizada_em = datetime('now'),
                    concluida_em = datetime('now'), protocolo = ? WHERE id = ?""",
                (_gerar_protocolo(), draft["id"]),
            )
            execute(
                "INSERT INTO andamentos (inscricao_id, texto) VALUES (?, ?)",
                (draft["id"], "Aguardando análise do CRF/MG"),
            )
            return redirect(url_for("inscricao.concluido"))

    return render_template(
        "inscricao/anexos.html", form=form, uploads_por_tipo=uploads_por_tipo, documentos=DOCUMENTOS_META,
        total_obrigatorios=len(DOCUMENTOS_OBRIGATORIOS),
        enviados_obrigatorios=sum(1 for t in DOCUMENTOS_OBRIGATORIOS if uploads_por_tipo.get(t)),
    )


@bp.post("/anexos/remover/<int:upload_id>")
def remover_anexo(upload_id):
    draft, resp = _require_draft(6)
    if resp:
        return resp

    upload = query_one("SELECT * FROM uploads WHERE id = ? AND inscricao_id = ?", (upload_id, draft["id"]))
    if upload:
        destino = Path(current_app.config["UPLOAD_DIR"]) / str(draft["id"]) / upload["nome_armazenado"]
        if destino.exists():
            destino.unlink()
        execute("DELETE FROM uploads WHERE id = ?", (upload_id,))

    return redirect(url_for("inscricao.anexos"))


def _salva_upload(inscricao_id, tipo_documento, file_storage):
    if file_storage is None or not getattr(file_storage, "filename", None):
        return
    destino = Path(current_app.config["UPLOAD_DIR"]) / str(inscricao_id)
    nome_original, nome_armazenado, content_type, tamanho = valida_e_salva_upload(file_storage, destino)
    execute(
        "INSERT INTO uploads (inscricao_id, tipo_documento, nome_original, nome_armazenado, content_type, tamanho_bytes) VALUES (?, ?, ?, ?, ?, ?)",
        (inscricao_id, tipo_documento, nome_original, nome_armazenado, content_type, tamanho),
    )


def _get_draft_concluida():
    draft_uid = session.get("inscricao_uid")
    if not draft_uid:
        return None
    return query_one("SELECT * FROM inscricoes WHERE draft_uid = ? AND concluida = 1", (draft_uid,))


def _fmt_datetime(value):
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")


def _contexto_status(draft):
    andamentos = query_all("SELECT * FROM andamentos WHERE inscricao_id = ? ORDER BY id", (draft["id"],))
    dados = query_one("SELECT * FROM dados_inscricao WHERE inscricao_id = ?", (draft["id"],))
    endereco = query_one("SELECT * FROM enderecos WHERE inscricao_id = ?", (draft["id"],))
    uploads = query_all("SELECT * FROM uploads WHERE inscricao_id = ? ORDER BY criado_em", (draft["id"],))

    data_nascimento = _parse_date(draft["data_nascimento"])
    total_etapas = len(andamentos)
    etapas_concluidas = sum(1 for a in andamentos if a["concluido"])
    etapa_atual = next((a["texto"] for a in reversed(andamentos) if not a["concluido"]), None)
    pendencia_texto = andamentos[-1]["texto"] if draft["situacao"] == "indeferido" and andamentos else None

    return {
        "nome": draft["nome"],
        "cpf": formata_cpf(draft["cpf"]),
        "data_nascimento": data_nascimento.strftime("%d/%m/%Y") if data_nascimento else None,
        "tipo_inscricao": draft["tipo_inscricao"],
        "situacao": draft["situacao"],
        "email": draft["email"],
        "celular": formata_celular(draft["celular"]),
        "forma_ingresso": FORMA_INGRESSO_LABEL.get(dados["forma_ingresso"]) if dados else None,
        "cidade_uf": f'{endereco["cidade"]}/{endereco["uf"]}' if endereco else None,
        "protocolo": draft["protocolo"],
        "enviado_em": _fmt_datetime(draft["concluida_em"]),
        "prazo_estimado_dias": draft["prazo_estimado_dias"],
        "pendencia_texto": pendencia_texto,
        "uploads": [
            {
                "tipo_label": TIPO_DOCUMENTO_LABEL.get(u["tipo_documento"], u["tipo_documento"]),
                "nome_original": u["nome_original"],
                "enviado_em": _fmt_datetime(u["criado_em"]),
            }
            for u in uploads
        ],
        "andamentos": andamentos,
        "total_etapas": total_etapas,
        "etapas_concluidas": etapas_concluidas,
        "percentual_progresso": round(etapas_concluidas / total_etapas * 100) if total_etapas else 0,
        "etapa_atual": etapa_atual,
    }


@bp.get("/status")
def status():
    draft = _get_draft_concluida()
    if draft is None:
        flash("Informe seu CPF para consultar sua inscrição.", "warning")
        return redirect(url_for("inscricao.passo00"))
    return render_template("inscricao/status.html", **_contexto_status(draft))


@bp.get("/concluido")
def concluido():
    draft = _get_draft_concluida()
    if draft is None:
        return redirect(url_for("inscricao.passo00"))
    return render_template("inscricao/status.html", **_contexto_status(draft))


@bp.post("/sair")
def sair():
    session.pop("inscricao_uid", None)
    return redirect(url_for("inscricao.passo00"))

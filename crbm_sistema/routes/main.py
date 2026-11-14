import re, secrets, json, os
from datetime import datetime
from werkzeug.utils import secure_filename
from flask import Blueprint, render_template, request, session, redirect, url_for, flash, jsonify, current_app
from models.database import (
    db, CRBM_Usuarios, CRBM_Documentos,
    CRBM_Profissionais, CRBM_Empresas, CRBM_Categorias,
    StatusRegistro, CRBM_Denuncias,
    CRBM_PreCadastro, StatusPreCadastro,
    CRBM_Notificacao, TipoNotificacao,
    agora_brasilia,
)

main_bp = Blueprint("main", __name__)


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "usuario_id" not in session:
            flash("Faça login para acessar esta área.", "warning")
            return redirect(url_for("auth.index"))
        return f(*args, **kwargs)
    return decorated


@main_bp.route("/validar-documentos", methods=["GET", "POST"])
def validar_documentos():
    resultado = None
    codigo = None
    if request.method == "POST":
        codigo = request.form.get("codigo", "").strip().upper()
        if codigo:
            doc = CRBM_Documentos.query.filter_by(codigo_autenticidade=codigo).first()
            if doc:
                resultado = {"encontrado": True, "valido": doc.is_valido(), "documento": doc}
            else:
                resultado = {"encontrado": False}
    return render_template("validar_documentos.html", resultado=resultado, codigo=codigo)


@main_bp.route("/pre-cadastro")
def pre_cadastro():
    from models.database import TipoPessoa
    categorias_pf = CRBM_Categorias.query.filter_by(ativo=True, tipo_pessoa=TipoPessoa.FISICA).all()
    categorias_pj = CRBM_Categorias.query.filter_by(ativo=True, tipo_pessoa=TipoPessoa.JURIDICA).all()
    return render_template("pre_cadastro.html",
                           categorias_pf=categorias_pf,
                           categorias_pj=categorias_pj)


@main_bp.route("/consulta-publica", methods=["GET", "POST"])
def consulta_publica():
    resultados = None
    form_data  = {}
    pesquisado = False

    if request.method == "POST":
        numero   = request.form.get("numero",   "").strip()
        nome     = request.form.get("nome",     "").strip()
        cpf_raw  = re.sub(r"\D", "", request.form.get("cpf_cnpj", ""))
        tipo     = request.form.get("tipo",     "todos")   # todos | profissional | empresa
        form_data = {"numero": numero, "nome": nome,
                     "cpf_cnpj": request.form.get("cpf_cnpj", ""), "tipo": tipo}
        pesquisado = True

        profissionais = []
        empresas      = []

        if tipo in ("todos", "profissional"):
            q = (db.session.query(CRBM_Profissionais, CRBM_Usuarios, CRBM_Categorias)
                 .join(CRBM_Usuarios,   CRBM_Profissionais.usuario_id   == CRBM_Usuarios.id)
                 .outerjoin(CRBM_Categorias, CRBM_Profissionais.categoria_id == CRBM_Categorias.id)
                 .filter(CRBM_Usuarios.ativo == True))
            if numero:
                q = q.filter(CRBM_Profissionais.numero_registro.ilike(f"%{numero}%"))
            if nome:
                q = q.filter(CRBM_Usuarios.nome.ilike(f"%{nome}%"))
            if cpf_raw:
                q = q.filter(CRBM_Usuarios.cpf_cnpj.ilike(f"%{cpf_raw}%"))
            profissionais = q.limit(100).all()

        if tipo in ("todos", "empresa"):
            q = (db.session.query(CRBM_Empresas, CRBM_Usuarios, CRBM_Categorias)
                 .join(CRBM_Usuarios,   CRBM_Empresas.usuario_id   == CRBM_Usuarios.id)
                 .outerjoin(CRBM_Categorias, CRBM_Empresas.categoria_id == CRBM_Categorias.id)
                 .filter(CRBM_Usuarios.ativo == True))
            if numero:
                q = q.filter(CRBM_Empresas.numero_registro.ilike(f"%{numero}%"))
            if nome:
                q = q.filter(CRBM_Empresas.razao_social.ilike(f"%{nome}%"))
            if cpf_raw:
                q = q.filter(CRBM_Empresas.cnpj.ilike(f"%{cpf_raw}%"))
            empresas = q.limit(100).all()

        resultados = {
            "profissionais": profissionais,
            "empresas":      empresas,
            "total":         len(profissionais) + len(empresas),
        }

    return render_template("consulta_publica.html",
                           resultados=resultados,
                           form_data=form_data,
                           pesquisado=pesquisado)


@main_bp.route("/pre-cadastro/consulta-profissional", methods=["GET", "POST"])
def pre_cadastro_consulta_prof():
    resultado  = None
    pesquisado = False
    categorias = CRBM_Categorias.query.filter_by(ativo=True).all()

    if request.method == "POST":
        cpf_raw      = re.sub(r"\D", "", request.form.get("cpf", ""))
        categoria_id = request.form.get("categoria_id", "")
        pesquisado   = True

        # ── Prioridade: busca pré-cadastro em andamento/enviado ──
        if cpf_raw:
            pre_cad = CRBM_PreCadastro.query.filter_by(cpf=cpf_raw).first()
            if pre_cad:
                return redirect(url_for("main.pre_cadastro_status", pre_id=pre_cad.id))

        # ── Fallback: busca profissionais já registrados no sistema ──
        q = (db.session.query(CRBM_Profissionais, CRBM_Usuarios, CRBM_Categorias)
             .join(CRBM_Usuarios,   CRBM_Profissionais.usuario_id   == CRBM_Usuarios.id)
             .outerjoin(CRBM_Categorias, CRBM_Profissionais.categoria_id == CRBM_Categorias.id))

        if cpf_raw:
            q = q.filter(CRBM_Usuarios.cpf_cnpj == cpf_raw)
        if categoria_id:
            try:
                q = q.filter(CRBM_Profissionais.categoria_id == int(categoria_id))
            except ValueError:
                pass

        row = q.first()
        if row:
            resultado = {"encontrado": True, "prof": row[0], "usuario": row[1], "categoria": row[2]}
        else:
            resultado = {"encontrado": False}

    return render_template("pre_cadastro_consulta_prof.html",
                           resultado=resultado, pesquisado=pesquisado,
                           categorias=categorias,
                           form_data=request.form if request.method == "POST" else {})


@main_bp.route("/pre-cadastro/consulta-empresa", methods=["GET", "POST"])
def pre_cadastro_consulta_emp():
    resultado  = None
    pesquisado = False
    categorias = CRBM_Categorias.query.filter_by(ativo=True).all()

    if request.method == "POST":
        cnpj_raw     = re.sub(r"\D", "", request.form.get("cnpj", ""))
        categoria_id = request.form.get("categoria_id", "")
        pesquisado   = True

        q = (db.session.query(CRBM_Empresas, CRBM_Usuarios, CRBM_Categorias)
             .join(CRBM_Usuarios,    CRBM_Empresas.usuario_id   == CRBM_Usuarios.id)
             .outerjoin(CRBM_Categorias, CRBM_Empresas.categoria_id == CRBM_Categorias.id))

        if cnpj_raw:
            q = q.filter(CRBM_Empresas.cnpj == cnpj_raw)
        if categoria_id:
            q = q.filter(CRBM_Empresas.categoria_id == int(categoria_id))

        row = q.first()
        if row:
            resultado = {"encontrado": True, "emp": row[0], "usuario": row[1], "categoria": row[2]}
        else:
            resultado = {"encontrado": False}

    return render_template("pre_cadastro_consulta_emp.html",
                           resultado=resultado, pesquisado=pesquisado,
                           categorias=categorias,
                           form_data=request.form if request.method == "POST" else {})


@main_bp.route("/denuncias", methods=["GET", "POST"])
def denuncias():
    protocolo = None
    erros     = []

    if request.method == "POST":
        # ── coleta campos ──────────────────────────────────────
        nome_den   = request.form.get("nome_denunciante",  "").strip()
        cpf_den    = re.sub(r"\D", "", request.form.get("cpf_denunciante", ""))
        email_den  = request.form.get("email_denunciante", "").strip().lower()
        endereco   = request.form.get("endereco",          "").strip()
        tel_cel    = request.form.get("telefone_celular",  "").strip()
        tel_fix    = request.form.get("telefone_fixo",     "").strip()
        nome_den2  = request.form.get("nome_denunciado",   "").strip()
        tipo_den2  = request.form.get("tipo_denunciado",   "profissional")
        reg_den2   = request.form.get("registro_denunciado", "").strip()
        descricao  = request.form.get("descricao",         "").strip()
        aceite     = request.form.get("aceite_termos")

        # ── validações ────────────────────────────────────────
        if not nome_den:            erros.append("Nome do denunciante é obrigatório.")
        if not cpf_den:             erros.append("CPF é obrigatório.")
        if not email_den:           erros.append("E-mail é obrigatório.")
        if not nome_den2:           erros.append("Nome do denunciado é obrigatório.")
        if not descricao:           erros.append("Descrição da denúncia é obrigatória.")
        if not aceite:              erros.append("É necessário aceitar os termos para prosseguir.")
        if len(descricao) < 30:     erros.append("A descrição deve ter pelo menos 30 caracteres.")

        if not erros:
            proto = "DEN-" + secrets.token_hex(4).upper()
            denuncia = CRBM_Denuncias(
                protocolo          = proto,
                nome_denunciante   = nome_den,
                cpf_denunciante    = cpf_den,
                email_denunciante  = email_den,
                endereco           = endereco,
                telefone_celular   = tel_cel,
                telefone_fixo      = tel_fix,
                nome_denunciado    = nome_den2,
                tipo_denunciado    = tipo_den2,
                registro_denunciado= reg_den2,
                descricao          = descricao,
                ip_address         = request.remote_addr,
            )
            db.session.add(denuncia)
            db.session.commit()
            protocolo = proto

    return render_template("denuncias.html", protocolo=protocolo, erros=erros,
                           form_data=request.form if request.method == "POST" else {})


@main_bp.route("/consulta-protocolos-processos")
def consulta_protocolos_processos():
    return render_template("consulta_protocolos_processos.html")


@main_bp.route("/consulta-protocolos-processos/processos", methods=["GET", "POST"])
def consultar_processos():
    resultados = None
    pesquisado = False
    form_data  = {}

    if request.method == "POST":
        num_processo = request.form.get("num_processo", "").strip()
        nome         = request.form.get("nome",         "").strip()
        cpf_cnpj_raw = re.sub(r"\D", "", request.form.get("cpf_cnpj", ""))
        form_data = {
            "num_processo": num_processo,
            "nome":         nome,
            "cpf_cnpj":     request.form.get("cpf_cnpj", ""),
        }
        pesquisado = True
        # TODO: query CRBM_Processos when model is implemented
        resultados = []

    return render_template("consultar_processos.html",
                           resultados=resultados,
                           pesquisado=pesquisado,
                           form_data=form_data)


@main_bp.route("/consulta-protocolos-processos/manifestacao-recurso", methods=["GET", "POST"])
def manifestacao_recurso():
    resultado  = None
    pesquisado = False
    form_data  = {}

    if request.method == "POST":
        num_processo  = request.form.get("num_processo",  "").strip()
        chave_acesso  = request.form.get("chave_acesso",  "").strip()
        form_data = {
            "num_processo": num_processo,
            "chave_acesso": chave_acesso,
        }
        pesquisado = True
        # TODO: query CRBM_Manifestacoes when model is implemented
        resultado = None

    return render_template("manifestacao_recurso.html",
                           resultado=resultado,
                           pesquisado=pesquisado,
                           form_data=form_data)


@main_bp.route("/consulta-protocolos-processos/protocolos", methods=["GET", "POST"])
def consultar_protocolos():
    resultados = None
    pesquisado = False
    form_data  = {}

    if request.method == "POST":
        num_protocolo = request.form.get("num_protocolo", "").strip()
        num_documento = request.form.get("num_documento", "").strip()
        nome          = request.form.get("nome",          "").strip()
        cpf_cnpj_raw  = re.sub(r"\D", "", request.form.get("cpf_cnpj", ""))
        form_data = {
            "num_protocolo": num_protocolo,
            "num_documento": num_documento,
            "nome":          nome,
            "cpf_cnpj":      request.form.get("cpf_cnpj", ""),
        }
        pesquisado = True
        # TODO: query CRBM_Protocolos when model is implemented
        resultados = []

    return render_template("consultar_protocolos.html",
                           resultados=resultados,
                           pesquisado=pesquisado,
                           form_data=form_data)


@main_bp.route("/pre-cadastro/novo/biomedico", methods=["GET", "POST"])
def pre_cadastro_novo_biomedico():
    return render_template("pre_cadastro_novo_biomedico.html")


@main_bp.route("/pre-cadastro/novo/biomedico/salvar-passo", methods=["POST"])
def pre_cadastro_salvar_passo():
    """
    AJAX — salva os dados de um passo específico no banco, identificado pelo CPF.
    Body JSON: { "passo": 2, "dados": { "cpf": "...", ...campos do passo } }
    """
    data      = request.get_json(silent=True) or {}
    passo     = int(data.get("passo", 0))
    form_data = data.get("dados", {})

    cpf_raw = re.sub(r"\D", "", str(form_data.get("cpf", "")))
    if not cpf_raw or len(cpf_raw) != 11:
        return jsonify({"ok": False, "erro": "CPF inválido ou não informado."})

    pre_cad = CRBM_PreCadastro.query.filter_by(cpf=cpf_raw).first()
    if not pre_cad:
        pre_cad = CRBM_PreCadastro(cpf=cpf_raw, ip_criacao=request.remote_addr)
        db.session.add(pre_cad)

    pre_cad.salvar_passo(passo, form_data)
    pre_cad.data_atualizacao = agora_brasilia()

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "erro": str(e)})

    return jsonify({
        "ok":         True,
        "id":         pre_cad.id,
        "passo_atual": pre_cad.passo_atual,
    })


@main_bp.route("/pre-cadastro/novo/biomedico/carregar/<cpf_raw>")
def pre_cadastro_carregar(cpf_raw):
    """
    AJAX — retorna os dados já salvos para um CPF, para auto-preenchimento.
    """
    cpf = re.sub(r"\D", "", cpf_raw)
    if len(cpf) != 11:
        return jsonify({"encontrado": False})

    pre_cad = CRBM_PreCadastro.query.filter_by(cpf=cpf).first()
    if not pre_cad:
        return jsonify({"encontrado": False})

    return jsonify({
        "encontrado":  True,
        "passo_atual": pre_cad.passo_atual,
        "status":      pre_cad.status.value,
        "dados": {
            "p2": pre_cad.dados_por_passo(2),
            "p3": pre_cad.dados_por_passo(3),
            "p4": pre_cad.dados_por_passo(4),
            "p5": pre_cad.dados_por_passo(5),
        }
    })


@main_bp.route("/pre-cadastro/novo/biomedico/finalizar", methods=["POST"])
def pre_cadastro_finalizar():
    """
    AJAX — recebe a senha do passo 7 e marca o pré-cadastro como ENVIADO.
    Body JSON: { "cpf": "...", "senha": "...", "confirma_senha": "..." }
    """
    data     = request.get_json(silent=True) or {}
    cpf_raw  = re.sub(r"\D", "", str(data.get("cpf", "")))
    senha    = data.get("senha", "")
    confirma = data.get("confirma_senha", "")

    if not cpf_raw:
        return jsonify({"ok": False, "erro": "CPF não informado."})
    if not senha or senha != confirma:
        return jsonify({"ok": False, "erro": "As senhas não conferem."})
    if len(senha) < 8:
        return jsonify({"ok": False, "erro": "A senha deve ter pelo menos 8 caracteres."})

    pre_cad = CRBM_PreCadastro.query.filter_by(cpf=cpf_raw).first()
    if not pre_cad:
        return jsonify({"ok": False, "erro": "Pré-cadastro não encontrado para este CPF."})

    pre_cad.set_senha(senha)
    pre_cad.status      = StatusPreCadastro.ENVIADO
    pre_cad.passo_atual = 7
    protocolo = pre_cad.gerar_protocolo()
    pre_cad.data_atualizacao = agora_brasilia()

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"ok": False, "erro": str(e)})

    # ── Enviar e-mail de confirmação de recebimento ───────────────────────────
    try:
        from utils.email import enviar_email_cadastro_recebido
        enviar_email_cadastro_recebido(pre_cad)
    except Exception:
        pass  # nunca quebra o fluxo principal

    return jsonify({"ok": True, "protocolo": protocolo, "pre_id": pre_cad.id})


# ── Status / Acompanhamento ───────────────────────────────────────────────────

@main_bp.route("/pre-cadastro/status/<pre_id>")
def pre_cadastro_status(pre_id):
    """
    Página de acompanhamento do pré-cadastro.
    Acessível pelo UUID do pré-cadastro (retornado após finalizar).
    """
    pre_cad = CRBM_PreCadastro.query.get(pre_id)
    if not pre_cad:
        flash("Pré-cadastro não encontrado.", "danger")
        return redirect(url_for("main.pre_cadastro"))

    notificacoes = pre_cad.notificacoes.all()

    # Dados resumidos de cada passo para exibição
    dados = {
        "p2": pre_cad.dados_por_passo(2),
        "p3": pre_cad.dados_por_passo(3),
        "p4": pre_cad.dados_por_passo(4),
        "p5": pre_cad.dados_por_passo(5),
    }

    # Badge de status
    status_map = {
        StatusPreCadastro.EM_ANDAMENTO: {"label": "EM ANDAMENTO", "cor": "gray"},
        StatusPreCadastro.ENVIADO:      {"label": "PENDENTE",     "cor": "yellow"},
        StatusPreCadastro.EM_ANALISE:   {"label": "EM ANÁLISE",   "cor": "blue"},
        StatusPreCadastro.APROVADO:     {"label": "DEFERIDO",     "cor": "green"},
        StatusPreCadastro.REJEITADO:    {"label": "INDEFERIDO",   "cor": "red"},
    }
    status_info = status_map.get(pre_cad.status, {"label": "PENDENTE", "cor": "yellow"})

    return render_template(
        "pre_cadastro_status.html",
        pre_cad=pre_cad,
        notificacoes=notificacoes,
        dados=dados,
        status_info=status_info,
        is_owner=(session.get("pre_cad_id") == pre_id),
    )


# ── Upload de foto de perfil ──────────────────────────────────────────────────

_FOTO_EXTS    = {'jpg', 'jpeg', 'png', 'webp', 'gif'}
_FOTO_MAX_MB  = 5

def _ext_ok(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in _FOTO_EXTS


@main_bp.route("/pre-cadastro/status/<pre_id>/foto", methods=["POST"])
def pre_cadastro_foto(pre_id):
    """Atualiza a foto de perfil do solicitante (apenas o próprio dono)."""
    # Só o dono logado pode alterar
    if session.get("pre_cad_id") != pre_id:
        flash("Acesso negado.", "danger")
        return redirect(url_for("main.pre_cadastro_status", pre_id=pre_id))

    pre_cad = CRBM_PreCadastro.query.get_or_404(pre_id)

    arquivo = request.files.get("foto")
    if not arquivo or arquivo.filename == "":
        flash("Nenhum arquivo selecionado.", "warning")
        return redirect(url_for("main.pre_cadastro_status", pre_id=pre_id))

    if not _ext_ok(arquivo.filename):
        flash("Formato inválido. Use JPG, PNG, WEBP ou GIF.", "warning")
        return redirect(url_for("main.pre_cadastro_status", pre_id=pre_id))

    # Lê os bytes e verifica tamanho
    dados = arquivo.read()
    if len(dados) > _FOTO_MAX_MB * 1024 * 1024:
        flash(f"A foto deve ter no máximo {_FOTO_MAX_MB} MB.", "warning")
        return redirect(url_for("main.pre_cadastro_status", pre_id=pre_id))

    # Remove foto antiga se existir
    if pre_cad.foto_perfil:
        caminho_antigo = os.path.join(
            current_app.root_path, "static", "uploads", "profile", pre_cad.foto_perfil
        )
        try:
            if os.path.isfile(caminho_antigo):
                os.remove(caminho_antigo)
        except Exception:
            pass

    # Salva novo arquivo com nome seguro + ID único
    ext       = arquivo.filename.rsplit('.', 1)[1].lower()
    nome_arq  = f"{pre_id[:8]}_{secrets.token_hex(6)}.{ext}"
    pasta     = os.path.join(current_app.root_path, "static", "uploads", "profile")
    os.makedirs(pasta, exist_ok=True)

    with open(os.path.join(pasta, nome_arq), "wb") as f:
        f.write(dados)

    pre_cad.foto_perfil      = nome_arq
    pre_cad.data_atualizacao = agora_brasilia()
    db.session.commit()

    flash("Foto de perfil atualizada com sucesso!", "success")
    return redirect(url_for("main.pre_cadastro_status", pre_id=pre_id))


@main_bp.route("/dashboard")
@login_required
def dashboard():
    usuario = CRBM_Usuarios.query.get(session["usuario_id"])
    if not usuario:
        session.clear()
        return redirect(url_for("auth.index"))
    return render_template("dashboard.html", usuario=usuario)

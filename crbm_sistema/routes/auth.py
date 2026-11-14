"""
Rotas de autenticação — login, cadastro, logout, recuperação de senha
"""

import re
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from models.database import (
    db, CRBM_Usuarios, CRBM_Profissionais, CRBM_Empresas,
    CRBM_Categorias, CRBM_TentativasLogin, CRBM_RecuperacaoSenha,
    CRBM_LogsSistema, TipoPessoa,
    CRBM_PreCadastro, StatusPreCadastro,
    agora_brasilia,
)

auth_bp = Blueprint("auth", __name__)


def _only_digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def _log(acao: str, descricao: str, usuario_id=None):
    log = CRBM_LogsSistema(
        acao=acao,
        descricao=descricao,
        usuario_id=usuario_id,
        ip_address=request.remote_addr,
    )
    db.session.add(log)


# ── GET / ────────────────────────────────────────────────────────────────────

@auth_bp.route("/")
@auth_bp.route("/login")
def index():
    # Usuário profissional/empresa já logado
    if "usuario_id" in session:
        return redirect(url_for("main.dashboard"))
    # Solicitante de pré-cadastro já logado → redireciona para o status dele
    if "pre_cad_id" in session:
        return redirect(url_for("main.pre_cadastro_status",
                                pre_id=session["pre_cad_id"]))
    categorias = CRBM_Categorias.query.filter_by(ativo=True).all()
    return render_template("index.html", categorias=categorias)


# ── POST /login ───────────────────────────────────────────────────────────────

@auth_bp.route("/login", methods=["POST"])
def login_post():
    cpf_cnpj = _only_digits(request.form.get("cpf_cnpj", ""))
    senha    = request.form.get("senha", "")

    tentativa = CRBM_TentativasLogin(
        cpf_cnpj   = cpf_cnpj,
        ip_address = request.remote_addr,
        user_agent = (request.headers.get("User-Agent") or "")[:300],
        sucesso    = False,
    )

    # ── 1. Tenta como profissional/empresa registrado (CRBM_Usuarios) ─────────
    usuario = CRBM_Usuarios.query.filter_by(cpf_cnpj=cpf_cnpj).first()

    if usuario and usuario.check_senha(senha):
        if not usuario.ativo:
            flash("Sua conta está inativa. Entre em contato com o conselho.", "warning")
            db.session.add(tentativa)
            db.session.commit()
            return redirect(url_for("auth.index"))

        tentativa.usuario_id = usuario.id
        tentativa.sucesso    = True
        usuario.ultimo_acesso = agora_brasilia()
        _log("LOGIN", f"Login realizado com sucesso — {cpf_cnpj}", usuario.id)
        db.session.add(tentativa)
        db.session.commit()

        session.permanent = True
        session["usuario_id"]   = usuario.id
        session["usuario_nome"] = usuario.nome
        session["tipo_pessoa"]  = usuario.tipo_pessoa.value

        flash(f"Bem-vindo(a), {usuario.nome.split()[0]}!", "success")
        return redirect(url_for("main.dashboard"))

    # ── 2. Tenta como solicitante de pré-cadastro (CRBM_PreCadastro) ──────────
    #    O CPF tem 11 dígitos. O solicitante define a senha no passo 7 do wizard.
    if len(cpf_cnpj) == 11:
        pre_cad = CRBM_PreCadastro.query.filter_by(cpf=cpf_cnpj).first()

        if pre_cad and pre_cad.senha_hash and pre_cad.check_senha(senha):
            # Login bem-sucedido como solicitante
            tentativa.sucesso = True
            _log("LOGIN_PRE_CAD",
                 f"Login de solicitante pré-cadastro — CPF {cpf_cnpj}")
            db.session.add(tentativa)
            db.session.commit()

            session.permanent    = True
            session["pre_cad_id"]   = pre_cad.id
            session["pre_cad_nome"] = pre_cad.nome or cpf_cnpj

            nome_exibicao = (pre_cad.nome or "").split()[0] if pre_cad.nome else "solicitante"
            flash(f"Bem-vindo(a), {nome_exibicao}! Aqui está o acompanhamento do seu pré-cadastro.", "success")
            return redirect(url_for("main.pre_cadastro_status", pre_id=pre_cad.id))

    # ── 3. Falha ──────────────────────────────────────────────────────────────
    if usuario:
        tentativa.usuario_id = usuario.id
    _log("LOGIN_FALHA", f"Tentativa de login falhou — {cpf_cnpj}")
    db.session.add(tentativa)
    db.session.commit()
    flash("CPF ou senha incorretos. Tente novamente.", "danger")
    return redirect(url_for("auth.index"))


# ── POST /cadastro ─────────────────────────────────────────────────────────────

@auth_bp.route("/cadastro", methods=["POST"])
def cadastro_post():
    nome             = request.form.get("nome", "").strip()
    cpf_cnpj         = _only_digits(request.form.get("cpf_cnpj", ""))
    email            = request.form.get("email", "").strip().lower()
    senha            = request.form.get("senha", "")
    confirmar_senha  = request.form.get("confirmar_senha", "")
    tipo             = request.form.get("tipo_pessoa", "PF")
    telefone         = request.form.get("telefone", "").strip()
    categoria_id     = request.form.get("categoria_id") or None

    # ── Validações básicas ──
    erros = []
    if not nome:            erros.append("Nome é obrigatório.")
    if not cpf_cnpj:        erros.append("CPF/CNPJ é obrigatório.")
    if not email:           erros.append("E-mail é obrigatório.")
    if not senha:           erros.append("Senha é obrigatória.")
    if len(senha) < 8:      erros.append("A senha deve ter ao menos 8 caracteres.")
    if senha != confirmar_senha: erros.append("As senhas não coincidem.")
    if tipo == "PF"  and len(cpf_cnpj) != 11:  erros.append("CPF inválido (deve ter 11 dígitos).")
    if tipo == "PJ"  and len(cpf_cnpj) != 14:  erros.append("CNPJ inválido (deve ter 14 dígitos).")
    if CRBM_Usuarios.query.filter_by(cpf_cnpj=cpf_cnpj).first(): erros.append("CPF/CNPJ já cadastrado.")
    if CRBM_Usuarios.query.filter_by(email=email).first():        erros.append("E-mail já cadastrado.")

    if erros:
        for e in erros:
            flash(e, "danger")
        return redirect(url_for("auth.index") + "#primeiro-acesso")

    tipo_pessoa = TipoPessoa.JURIDICA if tipo == "PJ" else TipoPessoa.FISICA

    usuario = CRBM_Usuarios(
        nome        = nome,
        cpf_cnpj    = cpf_cnpj,
        email       = email,
        tipo_pessoa = tipo_pessoa,
        telefone    = telefone,
        ativo       = True,
    )
    usuario.set_senha(senha)
    db.session.add(usuario)
    db.session.flush()  # gera o ID

    # Cria vínculo profissional ou empresa
    if tipo == "PJ":
        empresa = CRBM_Empresas(
            usuario_id   = usuario.id,
            razao_social = nome,
            cnpj         = cpf_cnpj,
            categoria_id = int(categoria_id) if categoria_id else None,
        )
        db.session.add(empresa)
    else:
        profissional = CRBM_Profissionais(
            usuario_id   = usuario.id,
            categoria_id = int(categoria_id) if categoria_id else None,
        )
        db.session.add(profissional)

    _log("CADASTRO", f"Novo cadastro — {cpf_cnpj}", usuario.id)
    db.session.commit()

    flash("Cadastro realizado com sucesso! Faça login para continuar.", "success")
    return redirect(url_for("auth.index"))


# ── POST /esqueceu-senha ───────────────────────────────────────────────────────

@auth_bp.route("/esqueceu-senha", methods=["POST"])
def esqueceu_senha():
    cpf_cnpj = _only_digits(request.form.get("cpf_cnpj", ""))
    email    = request.form.get("email", "").strip().lower()

    usuario = CRBM_Usuarios.query.filter_by(cpf_cnpj=cpf_cnpj, email=email).first()
    if usuario:
        recuperacao = CRBM_RecuperacaoSenha(usuario_id=usuario.id)
        db.session.add(recuperacao)
        _log("RECUPERACAO_SENHA", f"Solicitação de recuperação — {cpf_cnpj}", usuario.id)
        db.session.commit()
        # Em produção: enviar e-mail com recuperacao.token

    flash("Se os dados estiverem corretos, você receberá as instruções por e-mail.", "info")
    return redirect(url_for("auth.index"))


# ── GET /logout ───────────────────────────────────────────────────────────────

@auth_bp.route("/logout")
def logout():
    uid = session.get("usuario_id")
    if uid:
        _log("LOGOUT", "Logout realizado", uid)
        db.session.commit()
    session.clear()   # limpa usuario_id, pre_cad_id e qualquer outra chave
    flash("Logout realizado com sucesso.", "info")
    return redirect(url_for("auth.index"))

"""
Rotas do Painel Administrativo — prefixo /admin
Autenticação própria via /admin/login (credenciais no .env).
"""

import re
import urllib.request
import urllib.error
import json as _json
from datetime import datetime
from models.database import agora_brasilia
from functools import wraps
from flask import (Blueprint, render_template, request, session,
                   redirect, url_for, flash, jsonify, current_app)
from models.database import (
    db, CRBM_PreCadastro, StatusPreCadastro,
    CRBM_Notificacao, TipoNotificacao, CRBM_Usuarios,
    CRBM_ConfigSistema, CRBM_AcessoLog, CRBM_IPWhitelist,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


# ── Decorator de autenticação ─────────────────────────────────────────────────

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin_logged_in"):
            flash("Faça login como administrador para acessar o painel.", "warning")
            return redirect(url_for("admin.login"))
        return f(*args, **kwargs)
    return decorated


# ── Helper: nome do admin na sessão ──────────────────────────────────────────

def get_admin_nome():
    return session.get("admin_nome", "Admin")


# ── Helper: badge info de status ─────────────────────────────────────────────

STATUS_INFO = {
    StatusPreCadastro.EM_ANDAMENTO: {"label": "EM ANDAMENTO", "cor": "gray"},
    StatusPreCadastro.ENVIADO:      {"label": "PENDENTE",     "cor": "yellow"},
    StatusPreCadastro.EM_ANALISE:   {"label": "EM ANÁLISE",   "cor": "blue"},
    StatusPreCadastro.APROVADO:     {"label": "DEFERIDO",     "cor": "green"},
    StatusPreCadastro.REJEITADO:    {"label": "INDEFERIDO",   "cor": "red"},
}


# ══════════════════════════════════════════════════════════════════════════════
#  LOGIN / LOGOUT DO ADMIN
# ══════════════════════════════════════════════════════════════════════════════

@admin_bp.route("/login", methods=["GET"])
def login():
    """Página de login exclusiva do administrador."""
    if session.get("admin_logged_in"):
        return redirect(url_for("admin.index"))
    erro = request.args.get("erro")
    return render_template("admin_login.html", erro=erro)


@admin_bp.route("/login", methods=["POST"])
def login_post():
    """Valida credenciais do admin contra o .env."""
    usuario = request.form.get("usuario", "").strip()
    senha   = request.form.get("senha", "")

    admin_user  = current_app.config.get("ADMIN_USUARIO", "admin")
    admin_senha = current_app.config.get("ADMIN_SENHA",   "crbm@2025")

    if usuario == admin_user and senha == admin_senha:
        session.permanent = True
        session["admin_logged_in"] = True
        session["admin_nome"]      = usuario
        flash(f"Bem-vindo ao painel administrativo, {usuario}!", "success")
        # Redireciona para a página que tentou acessar, se houver
        next_url = request.args.get("next") or url_for("admin.pre_cadastros_lista")
        return redirect(next_url)

    flash("Usuário ou senha incorretos.", "danger")
    return redirect(url_for("admin.login") + "?erro=1")


@admin_bp.route("/logout")
def logout():
    """Encerra a sessão do admin."""
    session.pop("admin_logged_in", None)
    session.pop("admin_nome", None)
    flash("Logout do painel administrativo realizado.", "info")
    return redirect(url_for("admin.login"))


# ── Index ─────────────────────────────────────────────────────────────────────

@admin_bp.route("/")
@admin_required
def index():
    return redirect(url_for("admin.pre_cadastros_lista"))


# ── Lista de pré-cadastros ────────────────────────────────────────────────────

@admin_bp.route("/pre-cadastros")
@admin_required
def pre_cadastros_lista():
    status_filter = request.args.get("status", "")
    busca = request.args.get("q", "").strip()

    q = CRBM_PreCadastro.query

    if status_filter:
        try:
            q = q.filter_by(status=StatusPreCadastro(status_filter))
        except ValueError:
            pass

    if busca:
        termo = "%" + busca + "%"
        q = q.filter(
            db.or_(
                CRBM_PreCadastro.nome.ilike(termo),
                CRBM_PreCadastro.cpf.ilike(re.sub(r"\D", "", busca) + "%"),
                CRBM_PreCadastro.protocolo.ilike(termo),
            )
        )

    pre_cadastros = q.order_by(CRBM_PreCadastro.data_atualizacao.desc()).all()

    # Contagens por status para os filtros rápidos
    contagens = {"TODOS": CRBM_PreCadastro.query.count()}
    for s in StatusPreCadastro:
        contagens[s.value] = CRBM_PreCadastro.query.filter_by(status=s).count()

    return render_template(
        "admin_pre_cadastros.html",
        pre_cadastros=pre_cadastros,
        contagens=contagens,
        status_filter=status_filter,
        busca=busca,
        STATUS_INFO=STATUS_INFO,
        StatusPreCadastro=StatusPreCadastro,
    )


# ── Detalhe de um pré-cadastro ────────────────────────────────────────────────

@admin_bp.route("/pre-cadastros/<pre_id>")
@admin_required
def pre_cadastro_detalhe(pre_id):
    pre_cad = CRBM_PreCadastro.query.get_or_404(pre_id)
    notificacoes = pre_cad.notificacoes.order_by(
        CRBM_Notificacao.data_envio.asc()
    ).all()
    status_info = STATUS_INFO.get(pre_cad.status, {"label": "—", "cor": "gray"})
    dados = {
        "p2": pre_cad.dados_por_passo(2),
        "p3": pre_cad.dados_por_passo(3),
        "p4": pre_cad.dados_por_passo(4),
        "p5": pre_cad.dados_por_passo(5),
    }
    return render_template(
        "admin_pre_cadastro_detalhe.html",
        pre_cad=pre_cad,
        notificacoes=notificacoes,
        status_info=status_info,
        dados=dados,
        STATUS_INFO=STATUS_INFO,
        StatusPreCadastro=StatusPreCadastro,
        TipoNotificacao=TipoNotificacao,
    )


# ── Mudar status ──────────────────────────────────────────────────────────────

@admin_bp.route("/pre-cadastros/<pre_id>/status", methods=["POST"])
@admin_required
def pre_cadastro_mudar_status(pre_id):
    pre_cad = CRBM_PreCadastro.query.get_or_404(pre_id)
    novo_status_str = request.form.get("status", "")
    mensagem_auto  = request.form.get("mensagem_auto", "").strip()

    try:
        novo_status = StatusPreCadastro(novo_status_str)
        pre_cad.status = novo_status
        pre_cad.data_atualizacao = agora_brasilia()

        # Notificação automática de mudança de status (opcional)
        if mensagem_auto:
            tipo = TipoNotificacao.RETORNO if novo_status == StatusPreCadastro.APROVADO else TipoNotificacao.ALERTA
            notif = CRBM_Notificacao(
                pre_cadastro_id=pre_id,
                tipo=tipo,
                mensagem=mensagem_auto,
                enviado_por=get_admin_nome(),
            )
            db.session.add(notif)

        db.session.commit()
        flash("Status atualizado para " + STATUS_INFO[novo_status]["label"] + ".", "success")

        # ── Enviar e-mail de notificação de status ────────────────────────────
        try:
            from utils.email import enviar_email_status_alterado
            enviar_email_status_alterado(
                pre_cad,
                novo_status_valor=novo_status.value,
                mensagem_admin=mensagem_auto,
            )
        except Exception:
            pass  # nunca quebra o fluxo principal

    except (ValueError, Exception) as e:
        db.session.rollback()
        flash("Erro ao atualizar status: " + str(e), "danger")

    return redirect(url_for("admin.pre_cadastro_detalhe", pre_id=pre_id))


# ── Enviar notificação ────────────────────────────────────────────────────────

@admin_bp.route("/pre-cadastros/<pre_id>/notificar", methods=["POST"])
@admin_required
def pre_cadastro_notificar(pre_id):
    pre_cad = CRBM_PreCadastro.query.get_or_404(pre_id)
    tipo_str = request.form.get("tipo", "INFO")
    mensagem = request.form.get("mensagem", "").strip()

    if not mensagem:
        flash("A mensagem não pode estar vazia.", "warning")
        return redirect(url_for("admin.pre_cadastro_detalhe", pre_id=pre_id))

    try:
        notif = CRBM_Notificacao(
            pre_cadastro_id=pre_id,
            tipo=TipoNotificacao(tipo_str),
            mensagem=mensagem,
            enviado_por=get_admin_nome(),
        )
        db.session.add(notif)
        db.session.commit()
        flash("Notificação enviada com sucesso.", "success")

        # ── Enviar e-mail com o conteúdo da notificação ───────────────────────
        try:
            from utils.email import enviar_email_notificacao
            enviar_email_notificacao(pre_cad, notif)
        except Exception:
            pass  # nunca quebra o fluxo principal

    except Exception as e:
        db.session.rollback()
        flash("Erro: " + str(e), "danger")

    return redirect(url_for("admin.pre_cadastro_detalhe", pre_id=pre_id))


# ── Editar notificação ────────────────────────────────────────────────────────

@admin_bp.route("/pre-cadastros/<pre_id>/notificacao/<int:nid>/editar", methods=["POST"])
@admin_required
def notificacao_editar(pre_id, nid):
    notif = CRBM_Notificacao.query.get_or_404(nid)
    nova_msg  = request.form.get("mensagem", "").strip()
    novo_tipo = request.form.get("tipo", notif.tipo.value)

    if not nova_msg:
        flash("A mensagem não pode estar vazia.", "warning")
    else:
        try:
            notif.mensagem = nova_msg
            notif.tipo = TipoNotificacao(novo_tipo)
            db.session.commit()
            flash("Notificação atualizada.", "success")
        except Exception as e:
            db.session.rollback()
            flash("Erro: " + str(e), "danger")

    return redirect(url_for("admin.pre_cadastro_detalhe", pre_id=pre_id))


# ── Excluir notificação ───────────────────────────────────────────────────────

@admin_bp.route("/pre-cadastros/<pre_id>/notificacao/<int:nid>/excluir", methods=["POST"])
@admin_required
def notificacao_excluir(pre_id, nid):
    notif = CRBM_Notificacao.query.get_or_404(nid)
    db.session.delete(notif)
    db.session.commit()
    flash("Notificação removida.", "success")
    return redirect(url_for("admin.pre_cadastro_detalhe", pre_id=pre_id))


# ── Editar dados do pré-cadastro ──────────────────────────────────────────────

@admin_bp.route("/pre-cadastros/<pre_id>/editar", methods=["GET", "POST"])
@admin_required
def pre_cadastro_editar(pre_id):
    import json
    pre_cad = CRBM_PreCadastro.query.get_or_404(pre_id)

    if request.method == "GET":
        dados = {
            "p2": pre_cad.dados_por_passo(2),
            "p3": pre_cad.dados_por_passo(3),
            "p4": pre_cad.dados_por_passo(4),
            "p5": pre_cad.dados_por_passo(5),
        }
        return render_template("admin_pre_cadastro_editar.html",
                               pre_cad=pre_cad, dados=dados)

    # ── POST: salvar ──────────────────────────────────────────────────────────
    f = request.form

    # Campos diretos do modelo
    pre_cad.nome          = f.get("nome", "").strip()   or pre_cad.nome
    pre_cad.email         = f.get("email", "").strip().lower() or pre_cad.email
    pre_cad.categoria     = f.get("categoria",      pre_cad.categoria or "BIOMÉDICO")
    pre_cad.tipo_inscricao= f.get("tipo_inscricao", pre_cad.tipo_inscricao or "")

    # p2 — inscrição / identificação
    p2 = pre_cad.dados_por_passo(2)
    for k in ("nome", "nome_social", "tipo_inscricao"):
        v = f.get(f"p2_{k}", "").strip()
        if v: p2[k] = v
    pre_cad.dados_p2 = json.dumps(p2, ensure_ascii=False)

    # p3 — dados pessoais completos
    p3 = pre_cad.dados_por_passo(3)
    for k in ("doc_numero","doc_orgao","doc_uf","doc_data_emissao","doc_data_validade",
              "naturalidade","pais_nasc","estado_civil","data_nascimento","sexo","genero",
              "doador_orgaos","orientacao_sexual","identidades_genero",
              "nome_pai","nome_segundo_pai","nome_mae","nome_segunda_mae",
              "titulo_numero","titulo_zona","titulo_secao","titulo_data_emissao","titulo_cidade",
              "reserv_numero","reserv_serie","reserv_csm","reserv_data_emissao",
              "passaporte_numero","conselho_origem","num_registro_origem","data_inscricao_origem"):
        v = f.get(f"p3_{k}", "").strip()
        p3[k] = v  # permite limpar o campo também
    # Multi-select de áreas de atuação (mantém a mesma chave usada pelo wizard)
    areas = request.form.getlist("p3_areas_atuacao[]")
    p3["areas_atuacao[]"] = [a.strip() for a in areas if a.strip()]
    # Remove chave sem [] se existir (normalização)
    p3.pop("areas_atuacao", None)
    pre_cad.dados_p3 = json.dumps(p3, ensure_ascii=False)

    # p4 — contato / endereços
    p4 = pre_cad.dados_por_passo(4)
    for k in ("res_cep","res_logradouro","res_numero","res_complemento","res_cidade","res_bairro","res_pais",
              "com_cep","com_logradouro","com_numero","com_complemento","com_cidade","com_bairro","com_pais",
              "tel_residencial","tel_celular","tel_comercial","email","sub_regiao","tipo_correspondencia"):
        v = f.get(f"p4_{k}", "").strip()
        p4[k] = v
    pre_cad.dados_p4 = json.dumps(p4, ensure_ascii=False)

    # p5 — formação acadêmica
    p5 = pre_cad.dados_por_passo(5)
    for k in ("instituicao","campus","curso","nivel_curso","ano_conclusao",
              "data_inicio","data_colacao","data_conclusao","a_distancia",
              "especialidade","tipo_documento_acad","livro","folha",
              "num_registro_acad","data_registro","data_expedicao","data_entrega"):
        v = f.get(f"p5_{k}", "").strip()
        p5[k] = v
    pre_cad.dados_p5 = json.dumps(p5, ensure_ascii=False)

    pre_cad.data_atualizacao = agora_brasilia()
    db.session.commit()
    flash("Dados do registro atualizados com sucesso.", "success")
    return redirect(url_for("admin.pre_cadastro_detalhe", pre_id=pre_id))


# ═══════════════════════════════════════════════════════════════════════════════
#  SEGURANÇA — Bloqueio, Bot Detection, IP Log, Whitelist
# ═══════════════════════════════════════════════════════════════════════════════

@admin_bp.route("/seguranca")
@admin_required
def seguranca():
    """Painel de segurança: logs de acesso, bloqueios e whitelist."""
    # Configurações atuais
    bloq_bots  = CRBM_ConfigSistema.get("bloqueio_bots",  "true")  == "true"
    bloq_geral = CRBM_ConfigSistema.get("bloqueio_geral", "false") == "true"

    # Últimos 200 acessos (mais recentes primeiro)
    logs = (CRBM_AcessoLog.query
            .order_by(CRBM_AcessoLog.data.desc())
            .limit(200).all())

    # IPs na whitelist
    whitelist = CRBM_IPWhitelist.query.order_by(CRBM_IPWhitelist.data_adicao.desc()).all()
    whitelist_ips = {w.ip for w in whitelist}

    # Estatísticas rápidas
    total_acessos   = CRBM_AcessoLog.query.count()
    total_bots      = CRBM_AcessoLog.query.filter_by(is_bot=True).count()
    total_bloqueados= CRBM_AcessoLog.query.filter_by(bloqueado=True).count()

    return render_template(
        "admin_seguranca.html",
        bloq_bots=bloq_bots,
        bloq_geral=bloq_geral,
        logs=logs,
        whitelist=whitelist,
        whitelist_ips=whitelist_ips,
        total_acessos=total_acessos,
        total_bots=total_bots,
        total_bloqueados=total_bloqueados,
        now=agora_brasilia(),
    )


@admin_bp.route("/seguranca/toggle", methods=["POST"])
@admin_required
def seguranca_toggle():
    """Alterna bloqueio_bots ou bloqueio_geral."""
    chave = request.form.get("chave", "")
    if chave not in ("bloqueio_bots", "bloqueio_geral"):
        flash("Configuração inválida.", "danger")
        return redirect(url_for("admin.seguranca"))

    atual = CRBM_ConfigSistema.get(chave, "false") == "true"
    novo  = "false" if atual else "true"
    CRBM_ConfigSistema.set(chave, novo)

    labels = {
        "bloqueio_bots":  ("Bloqueio de bots",    "ativado", "desativado"),
        "bloqueio_geral": ("Bloqueio geral",       "ativado", "desativado"),
    }
    nome, on, off = labels[chave]
    flash(f"{nome} {on if novo == 'true' else off} com sucesso.", "success")
    return redirect(url_for("admin.seguranca"))


@admin_bp.route("/seguranca/whitelist/add", methods=["POST"])
@admin_required
def seguranca_whitelist_add():
    """Adiciona um IP à whitelist."""
    ip        = (request.form.get("ip") or "").strip()
    descricao = (request.form.get("descricao") or "").strip()

    if not ip:
        flash("IP não informado.", "warning")
        return redirect(url_for("admin.seguranca"))

    existente = CRBM_IPWhitelist.query.filter_by(ip=ip).first()
    if existente:
        flash(f"IP {ip} já está na whitelist.", "warning")
        return redirect(url_for("admin.seguranca"))

    try:
        entrada = CRBM_IPWhitelist(
            ip=ip,
            descricao=descricao or None,
            adicionado_por=get_admin_nome(),
        )
        db.session.add(entrada)
        db.session.commit()
        flash(f"IP {ip} adicionado à whitelist.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erro ao adicionar IP: {e}", "danger")

    return redirect(url_for("admin.seguranca"))


@admin_bp.route("/seguranca/whitelist/<int:wid>/remove", methods=["POST"])
@admin_required
def seguranca_whitelist_remove(wid):
    """Remove um IP da whitelist."""
    entrada = CRBM_IPWhitelist.query.get_or_404(wid)
    ip = entrada.ip
    db.session.delete(entrada)
    db.session.commit()
    flash(f"IP {ip} removido da whitelist.", "success")
    return redirect(url_for("admin.seguranca"))


@admin_bp.route("/seguranca/geo/<path:ip>")
@admin_required
def seguranca_geo(ip):
    """
    Retorna geolocalização do IP via ip-api.com (JSON).
    Também persiste os dados no banco (todos os logs com esse IP).
    """
    try:
        url = f"http://ip-api.com/json/{ip}?fields=status,country,countryCode,regionName,city,isp,org,query"
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = _json.loads(resp.read().decode())
    except Exception as e:
        return jsonify({"status": "fail", "erro": str(e)}), 502

    if data.get("status") == "success":
        # Persiste no log de acessos (para todos os registros desse IP ainda sem geo)
        try:
            CRBM_AcessoLog.query.filter_by(ip=ip, geo_ok=False).update({
                "pais":   data.get("country",    ""),
                "regiao": data.get("regionName", ""),
                "cidade": data.get("city",       ""),
                "isp":    data.get("isp",        ""),
                "geo_ok": True,
            }, synchronize_session=False)
            db.session.commit()
        except Exception:
            db.session.rollback()

    return jsonify(data)

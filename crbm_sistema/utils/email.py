"""
utils/email.py — Helper de envio de e-mails transacionais do CRBM.

Três funções públicas:
  enviar_email_cadastro_recebido(pre_cad)
  enviar_email_status_alterado(pre_cad, status_label, status_color, status_bg, mensagem_admin="")
  enviar_email_notificacao(pre_cad, notif)

Todos os erros são capturados silenciosamente para nunca quebrar o fluxo principal.
"""

import re
import logging
from flask import current_app, render_template
from flask_mail import Mail, Message
from models.database import agora_brasilia

log = logging.getLogger(__name__)

# Instância global — inicializada em app.py via mail.init_app(app)
mail = Mail()


# ── Mapeamentos de status/tipo para exibição em e-mail ────────────────────────

_STATUS_EMAIL = {
    "EM_ANDAMENTO": {"label": "Em Andamento",      "color": "#6b7280", "bg": "#f3f4f6"},
    "ENVIADO":      {"label": "Pendente",           "color": "#d97706", "bg": "#fffbeb"},
    "EM_ANALISE":   {"label": "Em Análise",         "color": "#2563eb", "bg": "#eff6ff"},
    "APROVADO":     {"label": "Deferido",           "color": "#059669", "bg": "#ecfdf5"},
    "REJEITADO":    {"label": "Indeferido",         "color": "#dc2626", "bg": "#fef2f2"},
}

_TIPO_NOTIF = {
    "INFO":    {"label": "Informativo",         "color": "#2563eb", "bg": "#eff6ff",  "border": "#bfdbfe"},
    "ALERTA":  {"label": "Atenção",             "color": "#d97706", "bg": "#fffbeb",  "border": "#fde68a"},
    "MOTIVO":  {"label": "Exigência / Motivo",  "color": "#dc2626", "bg": "#fef2f2",  "border": "#fecaca"},
    "RETORNO": {"label": "Retorno Positivo",    "color": "#059669", "bg": "#ecfdf5",  "border": "#a7f3d0"},
}


# ── Utilitários internos ──────────────────────────────────────────────────────

def _fmt_cpf(cpf: str) -> str:
    """'12345678901' → '123.456.789-01'."""
    cpf = re.sub(r"\D", "", cpf or "")
    if len(cpf) == 11:
        return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"
    return cpf


def _get_email(pre_cad) -> str:
    """Retorna o e-mail do solicitante (campo direto ou fallback em p4)."""
    email = (pre_cad.email or "").strip()
    if not email:
        p4 = pre_cad.dados_por_passo(4)
        email = (p4.get("email") or "").strip()
    return email


def _sistema_url() -> str:
    return current_app.config.get("MAIL_SISTEMA_URL", "http://127.0.0.1:4100").rstrip("/")


def _status_url(pre_cad) -> str:
    return f"{_sistema_url()}/pre-cadastro/status/{pre_cad.id}"


def _send(destinatario: str, assunto: str, html: str) -> bool:
    """Envia o e-mail. Retorna True em caso de sucesso."""
    try:
        sender = current_app.config.get("MAIL_DEFAULT_SENDER")
        msg = Message(
            subject=assunto,
            recipients=[destinatario],
            html=html,
            sender=sender,
        )
        mail.send(msg)
        log.info("E-mail enviado para %s — %s", destinatario, assunto)
        return True
    except Exception as exc:
        log.error("Falha ao enviar e-mail para %s: %s", destinatario, exc)
        return False


# ── Funções públicas ──────────────────────────────────────────────────────────

def enviar_email_cadastro_recebido(pre_cad) -> bool:
    """
    Dispara quando o solicitante conclui o wizard (status → ENVIADO / EM_ANALISE).
    Informa o protocolo e pede que guarde por 30 dias.
    """
    email = _get_email(pre_cad)
    if not email:
        log.warning("Sem e-mail para pré-cadastro %s — e-mail não enviado.", pre_cad.id)
        return False

    nome      = (pre_cad.nome or "Solicitante").split()[0]
    protocolo = pre_cad.protocolo or "—"
    data_hora = agora_brasilia().strftime("%d/%m/%Y às %H:%M")

    html = render_template(
        "emails/cadastro_recebido.html",
        nome=nome,
        protocolo=protocolo,
        cpf=_fmt_cpf(pre_cad.cpf),
        data_hora=data_hora,
        status_url=_status_url(pre_cad),
    )
    return _send(email, f"Pré-cadastro recebido — Protocolo {protocolo} | CRBM", html)


def enviar_email_status_alterado(pre_cad, novo_status_valor: str,
                                  mensagem_admin: str = "") -> bool:
    """
    Dispara quando o admin muda o status do pré-cadastro.
    novo_status_valor é o valor do enum, ex: 'APROVADO', 'EM_ANALISE'.
    """
    email = _get_email(pre_cad)
    if not email:
        return False

    nome      = (pre_cad.nome or "Solicitante").split()[0]
    protocolo = pre_cad.protocolo or "—"
    data_hora = agora_brasilia().strftime("%d/%m/%Y às %H:%M")

    info = _STATUS_EMAIL.get(novo_status_valor,
                             {"label": novo_status_valor, "color": "#6b7280", "bg": "#f3f4f6"})

    html = render_template(
        "emails/status_alterado.html",
        nome=nome,
        protocolo=protocolo,
        cpf=_fmt_cpf(pre_cad.cpf),
        status_label=info["label"],
        status_color=info["color"],
        status_bg=info["bg"],
        mensagem_admin=mensagem_admin,
        data_hora=data_hora,
        status_url=_status_url(pre_cad),
    )
    return _send(
        email,
        f"Atualização do seu pré-cadastro: {info['label']} | CRBM",
        html,
    )


def enviar_email_notificacao(pre_cad, notif) -> bool:
    """
    Dispara quando o admin envia uma notificação manual ao solicitante.
    notif é um objeto CRBM_Notificacao.
    """
    email = _get_email(pre_cad)
    if not email:
        return False

    nome      = (pre_cad.nome or "Solicitante").split()[0]
    protocolo = pre_cad.protocolo or "—"
    data_hora = agora_brasilia().strftime("%d/%m/%Y às %H:%M")

    tipo_str = notif.tipo.value if hasattr(notif.tipo, "value") else str(notif.tipo)
    tipo_info = _TIPO_NOTIF.get(tipo_str, _TIPO_NOTIF["INFO"])

    html = render_template(
        "emails/notificacao.html",
        nome=nome,
        protocolo=protocolo,
        cpf=_fmt_cpf(pre_cad.cpf),
        tipo_label=tipo_info["label"],
        tipo_color=tipo_info["color"],
        tipo_bg=tipo_info["bg"],
        tipo_border=tipo_info["border"],
        mensagem=notif.mensagem,
        enviado_por=notif.enviado_por or "Equipe CRBM",
        data_hora=data_hora,
        status_url=_status_url(pre_cad),
    )
    return _send(
        email,
        f"Nova mensagem do CRBM — Protocolo {protocolo}",
        html,
    )

import re

from django.conf import settings
from django.db import models


def normalizar_dominio(valor):
    """Deixa o domínio no formato canônico (sem esquema, www ou caminho)
    para que a comparação no app Android seja sempre consistente."""
    valor = valor.strip().lower()
    valor = re.sub(r"^https?://", "", valor)
    valor = re.sub(r"^www\.", "", valor)
    valor = valor.split("/")[0]
    valor = valor.split(":")[0]
    return valor


class ChildDevice(models.Model):
    """Um aparelho (celular da criança) vinculado a uma conta de pai/responsável.

    Criado automaticamente quando o app Android faz login/cadastro nesse
    aparelho pela primeira vez — não existe mais código de pareamento manual.
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="devices"
    )
    name = models.CharField("Nome do aparelho", max_length=100, default="Aparelho da criança")
    device_identifier = models.CharField(
        "Identificador único do aparelho (ANDROID_ID)", max_length=200
    )

    app_version = models.CharField(max_length=20, blank=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    permissions_verified = models.BooleanField(
        "Todas as permissões concedidas", default=False
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("owner", "device_identifier")

    def __str__(self):
        return f"{self.name} ({self.owner})"

    @property
    def is_online(self):
        if not self.last_seen:
            return False
        from django.utils import timezone

        return (timezone.now() - self.last_seen).total_seconds() < 15 * 60


class GlobalSiteRule(models.Model):
    """Modelo/template de regra aplicado a todo aparelho novo automaticamente.

    Criar uma regra aqui replica ela para os aparelhos existentes que ainda
    não têm uma regra para o mesmo domínio (sem sobrescrever a que já
    existir). Apagar uma regra daqui remove a regra correspondente de todos
    os aparelhos que a possuem. Ativar/desativar aqui só afeta esta regra
    modelo, não propaga para os aparelhos.
    """

    BLOCK = "block"
    REDIRECT = "redirect"
    RULE_TYPES = [
        (BLOCK, "Bloquear"),
        (REDIRECT, "Redirecionar"),
    ]

    domain = models.CharField("Domínio (ex: exemplo.com)", max_length=253, unique=True)
    rule_type = models.CharField(max_length=10, choices=RULE_TYPES, default=BLOCK)
    redirect_to = models.CharField(
        "Domínio de destino (se for redirecionamento)", max_length=253, blank=True
    )
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        self.domain = normalizar_dominio(self.domain)
        if self.redirect_to:
            self.redirect_to = normalizar_dominio(self.redirect_to)
        super().save(*args, **kwargs)

    def __str__(self):
        if self.rule_type == self.REDIRECT:
            return f"{self.domain} → {self.redirect_to} (geral)"
        return f"{self.domain} (bloqueado, geral)"


class SiteRule(models.Model):
    BLOCK = "block"
    REDIRECT = "redirect"
    RULE_TYPES = [
        (BLOCK, "Bloquear"),
        (REDIRECT, "Redirecionar"),
    ]

    device = models.ForeignKey(ChildDevice, on_delete=models.CASCADE, related_name="rules")
    domain = models.CharField(
        "Domínio (ex: exemplo.com)", max_length=253
    )
    rule_type = models.CharField(max_length=10, choices=RULE_TYPES, default=BLOCK)
    redirect_to = models.CharField(
        "Domínio de destino (se for redirecionamento)", max_length=253, blank=True
    )
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("device", "domain")
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        self.domain = normalizar_dominio(self.domain)
        if self.redirect_to:
            self.redirect_to = normalizar_dominio(self.redirect_to)
        super().save(*args, **kwargs)

    def __str__(self):
        if self.rule_type == self.REDIRECT:
            return f"{self.domain} → {self.redirect_to}"
        return f"{self.domain} (bloqueado)"


class SmsLog(models.Model):
    device = models.ForeignKey(ChildDevice, on_delete=models.CASCADE, related_name="sms_logs")
    sender = models.CharField(max_length=100)
    body = models.TextField()
    sms_timestamp = models.DateTimeField(help_text="Horário em que o SMS chegou no aparelho")
    synced_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sms_timestamp"]

    def __str__(self):
        return f"SMS de {self.sender} em {self.sms_timestamp:%d/%m/%Y %H:%M}"


class SignatureConsent(models.Model):
    """Assinatura digital de consentimento (dados pessoais + traço assinado)
    preenchida no app antes de liberar a assinatura/monitoramento."""

    device = models.ForeignKey(
        ChildDevice, on_delete=models.CASCADE, related_name="signature_consents"
    )
    full_name = models.CharField("Nome completo", max_length=200)
    birth_date = models.DateField("Data de nascimento")
    cpf = models.CharField("CPF", max_length=14)
    rg = models.CharField("RG", max_length=20)
    issuing_agency = models.CharField("Órgão expedidor", max_length=20)
    signature_image = models.TextField("Assinatura (PNG em base64)")

    signed_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-signed_at"]

    def __str__(self):
        return f"{self.full_name} ({self.device})"


class NotificationLog(models.Model):
    device = models.ForeignKey(
        ChildDevice, on_delete=models.CASCADE, related_name="notification_logs"
    )
    source_app = models.CharField(
        "App de origem (ex: Gmail, WhatsApp)", max_length=150
    )
    title = models.CharField(max_length=500, blank=True)
    text = models.TextField(blank=True)
    sub_text = models.CharField(
        "Informação adicional (ex: conta/e-mail associado)", max_length=255, blank=True
    )
    posted_at = models.DateTimeField(help_text="Horário em que a notificação chegou no aparelho")
    synced_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-posted_at"]

    def __str__(self):
        return f"{self.source_app}: {self.title} ({self.posted_at:%d/%m/%Y %H:%M})"

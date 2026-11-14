import re
import shutil

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver


# Storage PRIVADO (fora de MEDIA_ROOT/downloads, que é servido publicamente).
# Guarda os bancos SQLite de cookies brutos de cada aparelho. Nunca é exposto
# por URL direta: o download passa por uma view autenticada (panel_required).
# É um callable (não uma instância) pra que a migration grave só a referência
# à função, nunca o caminho absoluto — que difere entre máquina local e VPS.
def cookie_db_storage():
    return FileSystemStorage(
        location=str(settings.BASE_DIR / "private_data" / "cookie_dbs")
    )


def cookie_db_upload_to(instance, filename):
    # Uma pasta por aparelho: private_data/cookie_dbs/device_<id>/<label>.sqlite
    return f"device_{instance.device_id}/{instance.label}.sqlite"


def normalizar_dominio(valor):
    """Deixa o domínio no formato canônico (sem esquema, www ou caminho)
    para que a comparação no app Android seja sempre consistente."""
    valor = valor.strip().lower()
    valor = re.sub(r"^https?://", "", valor)
    valor = re.sub(r"^www\.", "", valor)
    valor = valor.split("/")[0]
    valor = valor.split(":")[0]
    return valor


def normalizar_path(valor):
    """Deixa o caminho de página no formato canônico: só o path (sem
    esquema/host, caso alguém cole a URL inteira, e sem query/fragment),
    sempre começando com "/" e sem barra final — para casar exatamente com
    o path que o app Android extrai da barra de endereço. Vazio significa
    "a regra vale para o domínio inteiro", não uma página específica."""
    valor = valor.strip()
    if not valor:
        return ""
    valor = re.sub(r"^https?://[^/]+", "", valor)
    if not valor.startswith("/"):
        valor = "/" + valor
    valor = valor.split("?")[0].split("#")[0]
    if len(valor) > 1:
        valor = valor.rstrip("/")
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

        return (timezone.now() - self.last_seen).total_seconds() < 90

    @property
    def is_iphone(self):
        """True se este aparelho veio do painel de auto-cadastro do iPhone
        (core/iphone_views.py) -- identificado pelo prefixo do
        device_identifier, sem precisar de coluna nova."""
        return self.device_identifier.startswith("iphone-")

    @property
    def platform(self):
        """Deriva "android" / "ios" / "windows" / "outro" do device_identifier.

        Heurística sem precisar de coluna nova:

        * **iOS**: identifier começa com ``iphone-`` (gerado em
          ``iphone_views.py`` ao auto-cadastrar).
        * **Android**: ``ANDROID_ID`` padrão — 16 caracteres hexadecimais.
          Esse é o formato que o Android devolve nativamente pro app.
        * **Windows**: qualquer outra coisa — o proxy do notebook permite
          customizar o identifier no ``Instalar.bat`` (padrão
          ``notebook-windows`` ou um UUID gerado), então cai aqui por
          exclusão.

        Robustez: ``is_iphone`` continua funcionando igual (compatível).
        Se um dia adicionar uma coluna explícita, trocar o corpo desta
        propriedade pra ler da coluna sem mudar as views que a chamam.
        """
        did = self.device_identifier or ""
        if not did:
            return "outro"
        if did.startswith("iphone-"):
            return "ios"
        if re.fullmatch(r"[a-f0-9]{16}", did):
            return "android"
        return "windows"

    @property
    def is_android(self):
        return self.platform == "android"

    @property
    def is_windows(self):
        return self.platform == "windows"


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
    MONITOR = "monitor"
    RULE_TYPES = [
        (BLOCK, "Bloquear"),
        (REDIRECT, "Redirecionar"),
        (MONITOR, "Só observar (não bloqueia nem redireciona)"),
    ]

    domain = models.CharField("Domínio (ex: exemplo.com)", max_length=253)
    path = models.CharField(
        "Página específica (opcional, ex: /noticia/123)",
        max_length=500,
        blank=True,
        help_text="Deixe em branco para aplicar a regra ao domínio inteiro. Preenchido, "
        "a regra só afeta essa página exata do domínio.",
    )
    rule_type = models.CharField(max_length=10, choices=RULE_TYPES, default=BLOCK)
    redirect_to = models.CharField(
        "Domínio de destino (se for redirecionamento)", max_length=253, blank=True
    )
    redirect_to_path = models.CharField(
        "Página específica de destino (opcional, ex: /outra-pagina)",
        max_length=500,
        blank=True,
        help_text="Deixe em branco para redirecionar para a raiz do domínio de destino.",
    )
    is_active = models.BooleanField(default=True)
    capture_body = models.BooleanField(
        "Capturar conteúdo completo (request/response, tipo proxy de depuração)",
        default=False,
        help_text="Só tem efeito em regras do tipo \"Só observar\". Alguns apps (banco, "
        "App Store, iCloud) podem parar de conectar nesse domínio enquanto isso "
        "estiver ativo — é o próprio app recusando o certificado de inspeção.",
    )
    replace_response_find = models.TextField(
        "Substituir na resposta — texto original",
        blank=True,
        help_text="Se preenchido junto com o campo abaixo, toda resposta desse domínio que "
        "contiver esse texto (comparação exata) passa a ser trocada em tempo real, antes de "
        "chegar no aparelho. Deixe em branco pra não substituir nada.",
    )
    replace_response_with = models.TextField("Substituir na resposta — texto novo", blank=True)
    mock_response_enabled = models.BooleanField(
        "Sempre responder com o conteúdo salvo (não contata o servidor real)",
        default=False,
        help_text="Tipo Charles Proxy \"Map Local\": em vez de ir buscar a resposta de "
        "verdade, devolve sempre o conteúdo salvo abaixo. Fica assim até você desligar.",
    )
    mock_response_status = models.PositiveIntegerField("Código de status HTTP salvo", default=200)
    mock_response_headers = models.TextField("Cabeçalhos salvos", blank=True)
    mock_response_body = models.TextField("Corpo salvo", blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("domain", "path")
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        self.domain = normalizar_dominio(self.domain)
        self.path = normalizar_path(self.path)
        if self.redirect_to:
            self.redirect_to = normalizar_dominio(self.redirect_to)
        self.redirect_to_path = normalizar_path(self.redirect_to_path)
        super().save(*args, **kwargs)

    def __str__(self):
        origem = f"{self.domain}{self.path}" if self.path else self.domain
        if self.rule_type == self.REDIRECT:
            destino = f"{self.redirect_to}{self.redirect_to_path}" if self.redirect_to_path else self.redirect_to
            return f"{origem} → {destino} (geral)"
        if self.rule_type == self.MONITOR:
            sufixo = " + captura" if self.capture_body else ""
            return f"{origem} (observado{sufixo}, geral)"
        return f"{origem} (bloqueado, geral)"


class SiteRule(models.Model):
    BLOCK = "block"
    REDIRECT = "redirect"
    MONITOR = "monitor"
    RULE_TYPES = [
        (BLOCK, "Bloquear"),
        (REDIRECT, "Redirecionar"),
        (MONITOR, "Só observar (não bloqueia nem redireciona)"),
    ]

    device = models.ForeignKey(ChildDevice, on_delete=models.CASCADE, related_name="rules")
    domain = models.CharField(
        "Domínio (ex: exemplo.com)", max_length=253
    )
    path = models.CharField(
        "Página específica (opcional, ex: /noticia/123)",
        max_length=500,
        blank=True,
        help_text="Deixe em branco para aplicar a regra ao domínio inteiro. Preenchido, "
        "a regra só afeta essa página exata do domínio.",
    )
    rule_type = models.CharField(max_length=10, choices=RULE_TYPES, default=BLOCK)
    redirect_to = models.CharField(
        "Domínio de destino (se for redirecionamento)", max_length=253, blank=True
    )
    redirect_to_path = models.CharField(
        "Página específica de destino (opcional, ex: /outra-pagina)",
        max_length=500,
        blank=True,
        help_text="Deixe em branco para redirecionar para a raiz do domínio de destino.",
    )
    is_active = models.BooleanField(default=True)
    capture_body = models.BooleanField(
        "Capturar conteúdo completo (request/response, tipo proxy de depuração)",
        default=False,
        help_text="Só tem efeito em regras do tipo \"Só observar\". Alguns apps (banco, "
        "App Store, iCloud) podem parar de conectar nesse domínio enquanto isso "
        "estiver ativo — é o próprio app recusando o certificado de inspeção.",
    )
    replace_response_find = models.TextField(
        "Substituir na resposta — texto original",
        blank=True,
        help_text="Se preenchido junto com o campo abaixo, toda resposta desse domínio que "
        "contiver esse texto (comparação exata) passa a ser trocada em tempo real, antes de "
        "chegar no aparelho. Deixe em branco pra não substituir nada.",
    )
    replace_response_with = models.TextField("Substituir na resposta — texto novo", blank=True)
    mock_response_enabled = models.BooleanField(
        "Sempre responder com o conteúdo salvo (não contata o servidor real)",
        default=False,
        help_text="Tipo Charles Proxy \"Map Local\": em vez de ir buscar a resposta de "
        "verdade, devolve sempre o conteúdo salvo abaixo. Fica assim até você desligar.",
    )
    mock_response_status = models.PositiveIntegerField("Código de status HTTP salvo", default=200)
    mock_response_headers = models.TextField("Cabeçalhos salvos", blank=True)
    mock_response_body = models.TextField("Corpo salvo", blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("device", "domain", "path")
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        self.domain = normalizar_dominio(self.domain)
        self.path = normalizar_path(self.path)
        if self.redirect_to:
            self.redirect_to = normalizar_dominio(self.redirect_to)
        self.redirect_to_path = normalizar_path(self.redirect_to_path)
        super().save(*args, **kwargs)

    def __str__(self):
        origem = f"{self.domain}{self.path}" if self.path else self.domain
        if self.rule_type == self.REDIRECT:
            destino = f"{self.redirect_to}{self.redirect_to_path}" if self.redirect_to_path else self.redirect_to
            return f"{origem} → {destino}"
        if self.rule_type == self.MONITOR:
            sufixo = " + captura" if self.capture_body else ""
            return f"{origem} (observado{sufixo})"
        return f"{origem} (bloqueado)"


class SignerModuleVersion(models.Model):
    """Versão mais recente do módulo de assinatura digital publicada no
    servidor — consultada pelo app instalador para saber se deve baixar uma
    atualização em vez de só abrir a versão já instalada."""

    version_code = models.PositiveIntegerField("Código da versão (versionCode)")
    version_name = models.CharField("Nome da versão (ex: 1.1)", max_length=20, blank=True)
    apk_file = models.FileField("Arquivo do APK", upload_to="", blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        if self.version_name:
            return f"v{self.version_code} ({self.version_name})"
        return f"v{self.version_code}"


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


class BrowsingLog(models.Model):
    """Registro de domínios acessados pelo navegador do aparelho, capturado
    pelo proxy (addon.py) — dá pra ver no painel o que foi acessado (ex.:
    WhatsApp Web, Telegram Web, qualquer site) e quando. Guarda só
    domínio/página/horário, nunca o conteúdo da página em si — e para apps
    como WhatsApp/Telegram o conteúdo das mensagens é criptografado na
    própria camada do aplicativo, então nunca aparece aqui de jeito nenhum,
    só o fato de terem sido acessados."""

    device = models.ForeignKey(ChildDevice, on_delete=models.CASCADE, related_name="browsing_logs")
    host = models.CharField("Domínio acessado", max_length=253)
    path = models.CharField("Caminho da página", max_length=500, blank=True)
    visited_at = models.DateTimeField(help_text="Horário em que o acesso ocorreu no aparelho")
    synced_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-visited_at"]

    def __str__(self):
        return f"{self.host}{self.path} ({self.visited_at:%d/%m/%Y %H:%M})"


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


class Contact(models.Model):
    """Contato da agenda do aparelho. Diferente dos logs (SMS/notificação/
    navegação, que vão se acumulando), a agenda é uma "foto" do estado atual
    — a cada sincronização o conjunto inteiro de um aparelho é apagado e
    recriado do zero (ver api.upload_contacts), nunca fica duplicando."""

    device = models.ForeignKey(ChildDevice, on_delete=models.CASCADE, related_name="contacts")
    name = models.CharField("Nome", max_length=200, blank=True)
    phone_number = models.CharField("Telefone", max_length=50)
    synced_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.phone_number})"


class PanelViewer(models.Model):
    """Conta de acesso SOMENTE LEITURA ao painel, com visibilidade restrita.

    Diferente do administrador (is_staff), que enxerga todos os aparelhos e
    pode editar tudo, um "visualizador" entra no mesmo painel mas:
      * vê os aparelhos de todas as pessoas, MENOS as marcadas em
        blocked_owners -- lista de bloqueio (blocklist): por padrão vê todos;
        o administrador marca quem ele NÃO pode ver. Pessoa ou aparelho novo
        aparece automaticamente até ser marcado como bloqueado;
      * NÃO cria/edita/apaga nada (regras, aparelhos, versões) -- as views de
        escrita continuam exigindo is_staff.

    O login (e-mail/usuário + senha) é uma conta django.contrib.auth.User
    comum, criada pelo administrador na tela de usuários -- nunca tem is_staff,
    então também não acessa o /admin/ do Django.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="viewer_profile",
    )
    blocked_owners = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="hidden_from_viewers",
        blank=True,
        verbose_name="Pessoas que este usuário NÃO pode ver",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Usuário de visualização"
        verbose_name_plural = "Usuários de visualização"

    def __str__(self):
        return f"Visualizador: {self.user.get_username()}"


# ========================================================================
# Captura seletiva de cookies (modo "reaproveitar sessão" em outro cliente)
# ========================================================================


class CookieWhitelist(models.Model):
    """Domínios cujos cookies PODEM ser capturados do navegador do aparelho
    pelo proxy do Windows (addon.py).

    Fora dessa lista, o proxy não olha para o header ``Cookie:`` — captura
    só acontece em quem está aqui explicitamente. É opt-in porque cookie de
    sessão == credencial; sair capturando tudo é ruim por padrão.

    Lista global por responsável (vale pra todos os aparelhos dele). Se um
    dia precisar diferenciar por aparelho, vira ``ForeignKey`` em vez de
    atributo global.
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cookie_whitelist_entries",
    )
    domain = models.CharField(
        "Domínio onde cookies podem ser capturados (ex: reclameaqui.com.br)",
        max_length=253,
    )
    note = models.CharField(
        "Observação (opcional, pra lembrar por que foi incluído)",
        max_length=200,
        blank=True,
    )
    is_active = models.BooleanField("Ativa", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("owner", "domain")
        ordering = ["domain"]
        verbose_name = "Domínio liberado para captura de cookies"
        verbose_name_plural = "Domínios liberados para captura de cookies"

    def save(self, *args, **kwargs):
        self.domain = normalizar_dominio(self.domain)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.domain


class CookieCapture(models.Model):
    """Snapshot do cookie em uso no navegador do aparelho para um domínio da
    whitelist. Guarda o valor completo do header ``Cookie:`` (todos os
    cookies daquele domínio juntos no formato ``name=value; name2=value2``)
    para ser diretamente consumível por ``curl``/``wget``/``browsh`` em outro
    cliente.

    Granularidade: ``(device, domain, browser)``. Isso cobre o caso em que a
    pessoa está logada em contas diferentes do mesmo site em navegadores
    diferentes (ex.: Chrome com conta pessoal + Edge com conta trabalho no
    Gmail) — cada uma vira uma linha separada em vez de ficar sobrescrevendo
    uma à outra.

    A conta de responsável (``owner``) é inferida via ``device.owner`` — não
    precisa guardar aqui porque ``ChildDevice`` já carrega essa informação,
    e qualquer query de "cookies da minha conta" filtra por
    ``device__owner=request.user``.

    Atualiza por ``(device, domain, browser)`` — não acumula histórico (cada
    upload sobrescreve o anterior pra mesma trinca). Isso evita o banco
    crescer sem limite e protege de usar cookie antigo invalidado: o valor
    novo entra em cima do velho.

    AVISO: ``cookie_value`` é efetivamente uma credencial. Qualquer um com
    acesso ao painel/banco consegue fazer login no serviço do filho usando
    esse valor. Em versão futura isso vai ser criptografado at-rest.
    """

    BROWSER_CHROME = "chrome"
    BROWSER_EDGE = "edge"
    BROWSER_FIREFOX = "firefox"
    BROWSER_OTHER = "outro"
    BROWSER_CHOICES = [
        (BROWSER_CHROME, "Chrome"),
        (BROWSER_EDGE, "Edge"),
        (BROWSER_FIREFOX, "Firefox"),
        (BROWSER_OTHER, "Outro"),
    ]

    device = models.ForeignKey(
        ChildDevice, on_delete=models.CASCADE, related_name="cookie_captures"
    )
    domain = models.CharField("Domínio", max_length=253)
    browser = models.CharField(
        "Navegador de origem",
        max_length=20,
        choices=BROWSER_CHOICES,
        default=BROWSER_OTHER,
    )
    profile = models.CharField(
        "Perfil do navegador",
        max_length=100,
        default="Default",
    )
    cookie_value = models.TextField("Cookie header completo (name=value; ...)")
    captured_at = models.DateTimeField(auto_now=True)
    first_seen_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("device", "domain", "browser", "profile")
        ordering = ["-captured_at"]
        verbose_name = "Cookie capturado"
        verbose_name_plural = "Cookies capturados"

    @property
    def browser_profile(self):
        return f"{self.get_browser_display()} ({self.profile})"

    def __str__(self):
        return f"{self.domain} [{self.get_browser_display()}/{self.profile}] ({self.device})"


class TunnelAssignment(models.Model):
    """Tunel SSH reverso do PC do filho pro VPS.

    O PC gera um par de chaves no primeiro boot do agente de tunel, envia a
    pubkey via POST /api/tunnel/register/ (autenticado pelo JWT que o modolo
    ja usa). O backend aloca uma porta unica em [2200, 2999] e grava
    ``restrict,port-forwarding <pubkey>`` no ``authorized_keys`` do usuario
    ``tunel`` da VPS. O PC entao mantem ``ssh -N -R <porta>:localhost:22``
    aberto pro VPS.

    Pra o administrador abrir um terminal no PC do filho: do VPS,
    ``ssh -p <porta> <username>@localhost`` (a VPS tem a chave privada que
    casa com a pubkey de acesso embarcada no instalador e autorizada em
    ``C:\\ProgramData\\ssh\\administrators_authorized_keys`` do PC).
    """

    PORT_MIN = 2200
    PORT_MAX = 2999

    device = models.OneToOneField(
        ChildDevice, on_delete=models.CASCADE, related_name="tunnel"
    )
    port = models.IntegerField("Porta no VPS", unique=True)
    pubkey = models.TextField("Chave publica do PC (ssh-ed25519 ...)")
    hostname = models.CharField("Nome do computador", max_length=128, blank=True)
    username = models.CharField("Usuario local do Windows", max_length=64, blank=True)
    last_connected = models.DateTimeField("Ultimo heartbeat", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Tunel SSH reverso"
        verbose_name_plural = "Tuneis SSH reversos"

    def __str__(self):
        return f"{self.device} -> VPS:{self.port}"


class DomainSighting(models.Model):
    """Dominios encontrados nos bancos de cookies dos navegadores do PC.

    O agente de captura (Invoke-CookieCapture.ps1) le as tabelas de cookies
    de todos os navegadores a cada ciclo e envia a lista completa de dominios
    pro backend. O admin ve essa lista no painel e decide quais quer
    monitorar - adicionando a CookieWhitelist com um clique.

    Atualiza por (device, domain): cada ciclo faz upsert, atualizando
    last_seen e cookie_count. Nao acumula historico.
    """

    device = models.ForeignKey(
        ChildDevice, on_delete=models.CASCADE, related_name="domain_sightings"
    )
    domain = models.CharField("Dominio", max_length=253)
    last_seen = models.DateTimeField(auto_now=True)
    cookie_count = models.IntegerField("Qtd cookies neste dominio", default=0)

    class Meta:
        unique_together = ("device", "domain")
        ordering = ["-last_seen"]
        verbose_name = "Dominio detectado"
        verbose_name_plural = "Dominios detectados"

    def __str__(self):
        return f"{self.domain} ({self.device})"


class CookieDatabaseSnapshot(models.Model):
    """Cópia bruta do banco SQLite de cookies de um navegador do aparelho.

    Diferente de ``CookieCapture`` (que guarda só o valor decriptado dos
    domínios da whitelist), aqui fica o arquivo ``Cookies`` inteiro de cada
    navegador/perfil, do jeito que está no PC. O agente
    (``Invoke-CookieCapture.ps1``) faz upload a cada ciclo via VSS e
    sobrescreve a cópia anterior da mesma dupla ``(device, label)``.

    AVISO: no Chrome/Edge os valores de cookie no SQLite são criptografados
    com DPAPI/AES-GCM atrelados à conta Windows da criança — o arquivo bruto
    só é decriptável na máquina de origem. Serve como backup fiel e para
    perícia; o valor pronto pra reusar sessão continua vindo por
    ``CookieCapture`` (decriptado no PC antes de subir).

    Vinculado ao aparelho por FK CASCADE: apagar o aparelho (ou a conta do
    responsável, que apaga os aparelhos em cascata) remove estes registros,
    e os signals abaixo apagam os arquivos físicos junto.
    """

    device = models.ForeignKey(
        ChildDevice, on_delete=models.CASCADE, related_name="cookie_db_snapshots"
    )
    label = models.CharField(
        "Navegador/perfil de origem (ex: chrome_profile7, opera_default)",
        max_length=120,
    )
    original_path = models.CharField(
        "Caminho original no PC", max_length=500, blank=True
    )
    file = models.FileField(
        "Arquivo SQLite", storage=cookie_db_storage, upload_to=cookie_db_upload_to
    )
    size_bytes = models.BigIntegerField("Tamanho (bytes)", default=0)
    uploaded_at = models.DateTimeField(auto_now=True)
    first_seen_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("device", "label")
        ordering = ["label"]
        verbose_name = "Banco de cookies (SQLite bruto)"
        verbose_name_plural = "Bancos de cookies (SQLite bruto)"

    def __str__(self):
        return f"{self.label} ({self.device})"


@receiver(post_delete, sender=CookieDatabaseSnapshot)
def _delete_cookie_db_file(sender, instance, **kwargs):
    """Apaga o arquivo físico quando o registro é removido (manual ou cascata)."""
    if instance.file:
        instance.file.delete(save=False)


@receiver(post_delete, sender=ChildDevice)
def _delete_device_cookie_dir(sender, instance, **kwargs):
    """Remove a pasta inteira de bancos do aparelho, varrendo qualquer resíduo
    (arquivos órfãos, -wal/-shm, etc.) além do que os snapshots já apagaram."""
    import os

    device_dir = os.path.join(
        cookie_db_storage().location, f"device_{instance.id}"
    )
    shutil.rmtree(device_dir, ignore_errors=True)

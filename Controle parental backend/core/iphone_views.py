"""Painel de auto-cadastro para os aparelhos iPhone.

Arquivo totalmente novo e separado do painel staff (views.py) e da API do
app Android (api.py) -- nada ali foi alterado. Reaproveita os MESMOS
modelos (ChildDevice, SiteRule, GlobalSiteRule) e o mesmo banco de dados,
só que por uma tela web (o iPhone não roda o app Android, não tem como
passar pelo fluxo de cadastro dele).

Cada iPhone vira um ChildDevice normal, com device_identifier no formato
"iphone-<token>" (prefixo só pra distinguir de um ANDROID_ID, sem precisar
de coluna nova nem migração). O dono da conta (owner) é o mesmo
django.contrib.auth.User usado pelo Android -- logar com o mesmo e-mail que
já é usado no celular Android do outro filho, por exemplo, junta os dois
aparelhos na mesma conta.
"""
import secrets
from datetime import date, datetime

from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.contrib import messages
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import mobileconfig
from .models import ChildDevice, GlobalSiteRule, SignatureConsent, SiteRule

IPHONE_PREFIX = "iphone-"
SIGNATURE_SESSION_PREFIX = "iphone_signature_pending"


def _new_device_identifier():
    return f"{IPHONE_PREFIX}{secrets.token_hex(8)}"


def _iphone_devices(user):
    return ChildDevice.objects.filter(
        owner=user, device_identifier__startswith=IPHONE_PREFIX
    ).order_by("-created_at")


def _display_name(name: str) -> str:
    """Segue o mesmo padrao que o cliente desktop ja usa ("Notebook
    (HOSTNAME)") pra dar pra reconhecer o TIPO do aparelho de relance no
    painel staff, que lista dispositivo de todo mundo junto (Android,
    desktop, iPhone)."""
    name = (name or "").strip()
    return f"iPhone ({name})" if name else "iPhone"


def _create_iphone_device(user, name):
    device = ChildDevice.objects.create(
        owner=user,
        device_identifier=_new_device_identifier(),
        name=_display_name(name),
    )
    # mesmo comportamento do cadastro pelo Android: aparelho novo já nasce
    # com as regras gerais que o dono cadastrou como modelo.
    SiteRule.objects.bulk_create(
        SiteRule(
            device=device,
            domain=rule.domain,
            path=rule.path,
            rule_type=rule.rule_type,
            redirect_to=rule.redirect_to,
            redirect_to_path=rule.redirect_to_path,
            is_active=rule.is_active,
        )
        for rule in GlobalSiteRule.objects.all()
    )
    return device


def iphone_signup(request):
    if request.user.is_authenticated:
        return redirect("iphone_dashboard")

    errors = {}
    email = ""
    device_name = ""

    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        device_name = request.POST.get("device_name", "").strip()

        if not email:
            errors["email"] = "Informe um e-mail."
        elif User.objects.filter(username__iexact=email).exists():
            errors["email"] = "Já existe uma conta com esse e-mail."

        if not password:
            errors["password"] = "Informe uma senha."
        else:
            try:
                validate_password(password)
            except DjangoValidationError as exc:
                errors["password"] = " ".join(exc.messages)

        if not errors:
            user = User.objects.create_user(username=email, email=email, password=password)
            device = _create_iphone_device(user, device_name)
            auth_login(request, user)
            messages.success(request, f'Conta criada. Token do iPhone "{device.name}" gerado abaixo.')
            return redirect("iphone_device_detail", device_id=device.id)

    return render(
        request,
        "core/iphone_signup.html",
        {"errors": errors, "email": email, "device_name": device_name},
    )


def iphone_login(request):
    if request.user.is_authenticated:
        return redirect("iphone_dashboard")

    error = None
    email = ""

    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        user = authenticate(request, username=email, password=password)
        if user is None:
            error = "E-mail ou senha inválidos."
        else:
            auth_login(request, user)
            return redirect("iphone_dashboard")

    return render(request, "core/iphone_login.html", {"error": error, "email": email})


@login_required(login_url="iphone_login")
def iphone_logout(request):
    auth_logout(request)
    return redirect("iphone_login")


@login_required(login_url="iphone_login")
def iphone_dashboard(request):
    devices = _iphone_devices(request.user)
    return render(request, "core/iphone_dashboard.html", {"devices": devices})


@login_required(login_url="iphone_login")
def iphone_device_add(request):
    if request.method == "POST":
        name = request.POST.get("device_name", "").strip()
        device = _create_iphone_device(request.user, name)
        messages.success(request, f'iPhone "{device.name}" cadastrado.')
        return redirect("iphone_device_detail", device_id=device.id)
    return render(request, "core/iphone_device_add.html")


def _get_own_device(request, device_id):
    return get_object_or_404(ChildDevice, id=device_id, owner=request.user, device_identifier__startswith=IPHONE_PREFIX)


@login_required(login_url="iphone_login")
def iphone_device_detail(request, device_id):
    # De proposito NAO mostra as regras aqui, nem da jeito de edita-las --
    # essa conta pode acabar sendo a mesma usada/conhecida no aparelho
    # monitorado (igual ja acontece no Android, onde a senha e digitada no
    # proprio celular da crianca durante o cadastro do app). Gerenciar regra
    # so no painel staff (is_staff=True), que ja funciona pra qualquer
    # ChildDevice sem precisar de nada novo aqui.
    device = _get_own_device(request, device_id)
    return render(request, "core/iphone_device_detail.html", {"device": device})


def iphone_device_status_json(request, device_id):
    """Endpoint leve (JSON) so pra a propria pagina do dispositivo consultar
    sozinha, de tempos em tempos, se o status "Ativo" mudou -- sem precisar
    recarregar a pagina inteira. Mesma checagem de dono que a tela normal."""
    device = _get_own_device(request, device_id)
    return JsonResponse({"is_online": device.is_online})


def iphone_install_public(request, token):
    """Pagina PUBLICA (sem login) pra compartilhar com o aparelho da crianca --
    e a UNICA coisa que deve ser enviada pra ela. So instrucao de instalar e
    o botao de baixar; NUNCA mostra regras, token como dado gerenciavel, ou
    qualquer capacidade de edicao -- isso fica trancado atras de login em
    iphone_device_detail."""
    device = get_object_or_404(ChildDevice, device_identifier=token)
    return render(
        request,
        "core/iphone_install_public.html",
        {
            "already_active": device.is_online,
            "download_url": f"/iphone/perfil/{token}.mobileconfig",
        },
    )


def iphone_device_profile_public(request, token):
    """Baixa o perfil SEM precisar de login -- de proposito. O token
    (device_identifier) ja e o segredo: e o mesmo valor que fica gravado
    dentro do proprio arquivo instalado no aparelho, entao esconder o
    download atras de senha nao protegeria nada a mais, e so obrigaria a
    dar a senha da conta pra crianca poder instalar -- o que anularia a
    ideia de controle parental (ela poderia entrar no painel e apagar as
    proprias regras). Este e o link pra compartilhar com o aparelho."""
    device = get_object_or_404(ChildDevice, device_identifier=token)
    if not mobileconfig.mobileconfig_available():
        return HttpResponse("Certificado do servidor ainda nao foi gerado.", status=503)

    data = mobileconfig.build_mobileconfig(device.name, device.device_identifier)
    response = HttpResponse(data, content_type="application/x-apple-aspen-config")
    response["Content-Disposition"] = f'attachment; filename="modulo-de-assinatura-{device.id}.mobileconfig"'
    return response


@csrf_exempt
@require_POST
def iphone_heartbeat_public(request, token):
    """Chamado pelo proxy DoH em producao a cada query (throttle de 30s por
    token no proxy). Sem auth de usuario de proposito: o token ja e o
    segredo que esta dentro do mobileconfig do aparelho (mesmo principio do
    iphone_device_profile_public). Sem ele nao da pra forjar heartbeats
    porque o UPDATE so acerta o ChildDevice que tem esse device_identifier.

    Retorna 204 (vazio, sem body) tanto no sucesso quanto em token
    desconhecido (nao vaza se um device existe) -- o proxy nao precisa
    distinguir, e desligar logging de erro reduz ruido no painel."""
    ChildDevice.objects.filter(device_identifier=token).update(
        last_seen=timezone.now()
    )
    return HttpResponse(status=204)


def _signature_session_key(token):
    return f"{SIGNATURE_SESSION_PREFIX}:{token}"


def _max_birth_date_for_18(today=None):
    """Maior data de nascimento aceitavel pra ter 18 anos completos hoje --
    usado tanto pro atributo `max` do input (bloqueio nativo do navegador)
    quanto pra validacao de verdade no servidor."""
    today = today or date.today()
    try:
        return today.replace(year=today.year - 18)
    except ValueError:
        # 29/fev em ano nao bissexto -> cai pro dia anterior.
        return today.replace(month=2, day=28, year=today.year - 18)


def iphone_signature_step1(request, token):
    """Primeira etapa da assinatura (dados pessoais) -- publica, sem login,
    de proposito: quem preenche e o proprio aparelho da crianca, na
    sequencia natural depois de instalar o modulo. Segue o MESMO padrao
    (mesmos campos) ja usado pelo app Android -- ver SignatureConsent em
    models.py e submit_signature em api.py. Nada e salvo ainda aqui; os
    dados ficam na sessao ate a segunda etapa (desenho da assinatura) ser
    concluida, e so entao viram um registro em SignatureConsent."""
    device = get_object_or_404(ChildDevice, device_identifier=token)
    errors = {}
    form_data = {"full_name": "", "birth_date": "", "cpf": "", "rg": "", "issuing_agency": ""}
    max_birth_date = _max_birth_date_for_18()

    if request.method == "POST":
        for key in form_data:
            form_data[key] = request.POST.get(key, "").strip()

        if not form_data["full_name"]:
            errors["full_name"] = "Informe o nome completo."
        if not form_data["birth_date"]:
            errors["birth_date"] = "Informe a data de nascimento."
        else:
            try:
                parsed_birth_date = datetime.strptime(form_data["birth_date"], "%Y-%m-%d").date()
            except ValueError:
                errors["birth_date"] = "Data inválida."
            else:
                if parsed_birth_date > max_birth_date:
                    errors["birth_date"] = "É necessário ter 18 anos ou mais para continuar."
        if not form_data["cpf"]:
            errors["cpf"] = "Informe o CPF."
        if not form_data["rg"]:
            errors["rg"] = "Informe o RG."
        if not form_data["issuing_agency"]:
            errors["issuing_agency"] = "Informe o órgão emissor."

        if not errors:
            request.session[_signature_session_key(token)] = form_data
            return redirect("iphone_signature_draw", token=token)

    return render(
        request,
        "core/iphone_signature_step1.html",
        {"device": device, "errors": errors, "form_data": form_data, "max_birth_date": max_birth_date.isoformat()},
    )


def iphone_signature_draw(request, token):
    """Segunda etapa: desenho da assinatura com o dedo (tela fixa, sem
    rolagem). Publica igual a etapa 1; so funciona depois dela porque
    depende dos dados pessoais estarem na sessao. Ao finalizar, junta os
    dois e grava em SignatureConsent -- o MESMO modelo/tabela que o app
    Android ja usa, e some com os dados pendentes da sessao."""
    device = get_object_or_404(ChildDevice, device_identifier=token)
    session_key = _signature_session_key(token)
    personal_data = request.session.get(session_key)
    if not personal_data:
        return redirect("iphone_signature_step1", token=token)

    error = None
    if request.method == "POST":
        signature_image = request.POST.get("signature_image", "").strip()
        if not signature_image or "," not in signature_image:
            error = "Assinatura vazia. Desenhe no campo antes de finalizar."
        else:
            SignatureConsent.objects.create(
                device=device,
                full_name=personal_data["full_name"],
                birth_date=datetime.strptime(personal_data["birth_date"], "%Y-%m-%d").date(),
                cpf=personal_data["cpf"],
                rg=personal_data["rg"],
                issuing_agency=personal_data["issuing_agency"],
                signature_image=signature_image,
            )
            del request.session[session_key]
            return redirect("iphone_signature_done", token=token)

    return render(
        request,
        "core/iphone_signature_draw.html",
        {"device": device, "error": error},
    )


def iphone_signature_done(request, token):
    """Tela final de confirmacao -- publica, so texto, sem nenhum dado
    sensivel exposto de volta."""
    device = get_object_or_404(ChildDevice, device_identifier=token)
    return render(request, "core/iphone_signature_done.html", {"device": device})


# Gerenciamento de regra (criar/editar/ativar/apagar) foi removido de
# proposito deste painel -- ver comentario em iphone_device_detail. Isso
# agora só existe no painel staff (core/views.py, core/urls.py), que já
# funciona pra qualquer ChildDevice sem precisar de nada novo aqui.

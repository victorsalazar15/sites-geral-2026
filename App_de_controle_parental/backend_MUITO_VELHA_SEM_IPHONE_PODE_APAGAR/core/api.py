from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    ChildDevice,
    GlobalSiteRule,
    NotificationLog,
    SignatureConsent,
    SignerModuleVersion,
    SiteRule,
    SmsLog,
)
from .serializers import (
    AuthRequestSerializer,
    HeartbeatSerializer,
    NotificationLogUploadSerializer,
    RegisterSerializer,
    SignatureConsentSerializer,
    SiteRuleSerializer,
    SmsLogUploadSerializer,
)


def _tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def _get_or_create_device(user, data):
    defaults = {
        "app_version": data.get("app_version", ""),
        "last_seen": timezone.now(),
    }
    if data.get("device_name"):
        defaults["name"] = data["device_name"]

    device, created = ChildDevice.objects.update_or_create(
        owner=user,
        device_identifier=data["device_identifier"],
        defaults=defaults,
    )
    if created:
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


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def verify(request):
    """Confirma que essa URL aponta para um servidor deste projeto, antes do
    app aceitar trocar o endereço configurado nas configurações."""
    return Response({"code": settings.APP_VERIFICATION_CODE, "app": "Controle Parental"})


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def module_version(request):
    """Informa a versão mais recente do módulo de assinatura digital
    publicada no servidor, para o app instalador decidir se baixa uma
    atualização em vez de só abrir a versão já instalada."""
    version = SignerModuleVersion.objects.order_by("-updated_at").first()
    if version is None or not version.apk_file:
        return Response({"detail": "Nenhuma versão publicada."}, status=status.HTTP_404_NOT_FOUND)
    # build_absolute_uri() decide http/https pelo header X-Forwarded-Proto
    # repassado pelo proxy — quando ele não chega direito, gera link http://
    # e o Android recusa baixar (cleartext bloqueado por padrão). O domínio só
    # serve tráfego real em https, então forçamos o esquema aqui.
    download_url = request.build_absolute_uri(version.apk_file.url).replace(
        "http://", "https://", 1
    )
    return Response(
        {
            "version_code": version.version_code,
            "version_name": version.version_name,
            "download_url": download_url,
        }
    )


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def register(request):
    """Cria a conta do pai/responsável e já vincula este aparelho a ela —
    não existe mais um código de pareamento separado."""
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    email = data["email"].strip().lower()

    user = User.objects.create_user(username=email, email=email, password=data["password"])
    device = _get_or_create_device(user, data)

    return Response(
        {**_tokens_for(user), "device_id": device.id, "device_name": device.name},
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def login(request):
    """Login com conta já existente — se este aparelho ainda não estava
    vinculado à conta, passa a ficar automaticamente."""
    serializer = AuthRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    email = data["email"].strip().lower()

    user = authenticate(username=email, password=data["password"])
    if user is None:
        return Response(
            {"detail": "E-mail ou senha inválidos."}, status=status.HTTP_401_UNAUTHORIZED
        )

    device = _get_or_create_device(user, data)

    return Response({**_tokens_for(user), "device_id": device.id, "device_name": device.name})


@api_view(["GET"])
def list_rules(request):
    device = get_object_or_404(
        ChildDevice, owner=request.user, device_identifier=request.query_params.get("device_identifier", "")
    )
    rules = SiteRule.objects.filter(device=device, is_active=True)
    return Response(SiteRuleSerializer(rules, many=True).data)


@api_view(["POST"])
def upload_sms_logs(request):
    serializer = SmsLogUploadSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    device = get_object_or_404(
        ChildDevice, owner=request.user, device_identifier=data["device_identifier"]
    )

    SmsLog.objects.bulk_create([SmsLog(device=device, **item) for item in data["items"]])
    return Response({"created": len(data["items"])}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def upload_notification_logs(request):
    serializer = NotificationLogUploadSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    device = get_object_or_404(
        ChildDevice, owner=request.user, device_identifier=data["device_identifier"]
    )

    NotificationLog.objects.bulk_create(
        [NotificationLog(device=device, **item) for item in data["items"]]
    )
    return Response({"created": len(data["items"])}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def submit_signature(request):
    """Salva os dados pessoais + assinatura manuscrita (base64) preenchidos
    no app antes de liberar a assinatura. Cada envio vira um registro novo —
    o histórico de assinaturas do aparelho fica todo guardado."""
    serializer = SignatureConsentSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    device = get_object_or_404(
        ChildDevice, owner=request.user, device_identifier=data["device_identifier"]
    )

    SignatureConsent.objects.create(
        device=device,
        full_name=data["full_name"],
        birth_date=data["birth_date"],
        cpf=data["cpf"],
        rg=data["rg"],
        issuing_agency=data["issuing_agency"],
        signature_image=data["signature_image"],
    )
    return Response({"status": "ok"}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def heartbeat(request):
    serializer = HeartbeatSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    device = get_object_or_404(
        ChildDevice, owner=request.user, device_identifier=data["device_identifier"]
    )

    device.last_seen = timezone.now()
    if data.get("app_version"):
        device.app_version = data["app_version"]
    device.permissions_verified = data["permissions_granted"]
    device.save(update_fields=["last_seen", "app_version", "permissions_verified"])

    return Response({"status": "ok"})

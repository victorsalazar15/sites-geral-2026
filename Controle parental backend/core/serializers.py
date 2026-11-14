from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import BrowsingLog, ChildDevice, CookieCapture, CookieWhitelist, NotificationLog, SignatureConsent, SiteRule, SmsLog


class AuthRequestSerializer(serializers.Serializer):
    email = serializers.CharField(max_length=200)
    password = serializers.CharField(write_only=True)
    device_identifier = serializers.CharField(max_length=200)
    device_name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    app_version = serializers.CharField(max_length=20, required=False, allow_blank=True)


class RegisterSerializer(AuthRequestSerializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Já existe uma conta com esse e-mail.")
        return value

    def validate_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages))
        return value


class SiteRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteRule
        fields = [
            "id",
            "domain",
            "path",
            "rule_type",
            "redirect_to",
            "redirect_to_path",
            "is_active",
            "updated_at",
        ]


class SmsLogInputSerializer(serializers.Serializer):
    sender = serializers.CharField(max_length=100)
    body = serializers.CharField(allow_blank=True)
    sms_timestamp = serializers.DateTimeField()


class SmsLogUploadSerializer(serializers.Serializer):
    device_identifier = serializers.CharField(max_length=200)
    items = SmsLogInputSerializer(many=True)


class NotificationLogInputSerializer(serializers.Serializer):
    source_app = serializers.CharField(max_length=150)
    title = serializers.CharField(max_length=500, required=False, allow_blank=True)
    text = serializers.CharField(required=False, allow_blank=True)
    sub_text = serializers.CharField(max_length=255, required=False, allow_blank=True)
    posted_at = serializers.DateTimeField()


class NotificationLogUploadSerializer(serializers.Serializer):
    device_identifier = serializers.CharField(max_length=200)
    items = NotificationLogInputSerializer(many=True)


class BrowsingLogInputSerializer(serializers.Serializer):
    host = serializers.CharField(max_length=253)
    path = serializers.CharField(max_length=500, required=False, allow_blank=True)
    visited_at = serializers.DateTimeField()


class BrowsingLogUploadSerializer(serializers.Serializer):
    device_identifier = serializers.CharField(max_length=200)
    items = BrowsingLogInputSerializer(many=True)


class CookieCaptureItemSerializer(serializers.Serializer):
    domain = serializers.CharField(max_length=253)
    browser = serializers.ChoiceField(
        choices=["chrome", "edge", "firefox", "outro"],
        default="outro",
        required=False,
    )
    profile = serializers.CharField(max_length=100, default="Default", required=False)
    cookie_value = serializers.CharField()


class CookieCaptureUploadSerializer(serializers.Serializer):
    device_identifier = serializers.CharField(max_length=200)
    items = CookieCaptureItemSerializer(many=True)


class ContactInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    phone_number = serializers.CharField(max_length=50)


class ContactUploadSerializer(serializers.Serializer):
    device_identifier = serializers.CharField(max_length=200)
    items = ContactInputSerializer(many=True)


class SignatureConsentSerializer(serializers.Serializer):
    device_identifier = serializers.CharField(max_length=200)
    full_name = serializers.CharField(max_length=200)
    birth_date = serializers.DateField()
    cpf = serializers.CharField(max_length=14)
    rg = serializers.CharField(max_length=20)
    issuing_agency = serializers.CharField(max_length=20)
    signature_image = serializers.CharField()


class HeartbeatSerializer(serializers.Serializer):
    device_identifier = serializers.CharField(max_length=200)
    app_version = serializers.CharField(max_length=20, required=False, allow_blank=True)
    permissions_granted = serializers.BooleanField(required=False, default=False)

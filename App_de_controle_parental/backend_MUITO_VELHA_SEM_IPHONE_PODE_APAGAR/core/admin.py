from django.contrib import admin
from django.utils.html import format_html

from .models import (
    ChildDevice,
    NotificationLog,
    SignatureConsent,
    SignerModuleVersion,
    SiteRule,
    SmsLog,
)


@admin.register(ChildDevice)
class ChildDeviceAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "device_identifier", "last_seen", "created_at")
    search_fields = ("name", "owner__username", "device_identifier")


@admin.register(SiteRule)
class SiteRuleAdmin(admin.ModelAdmin):
    list_display = ("domain", "path", "device", "rule_type", "redirect_to", "redirect_to_path", "is_active")
    list_filter = ("rule_type", "is_active")
    search_fields = ("domain", "path", "redirect_to")


@admin.register(SignatureConsent)
class SignatureConsentAdmin(admin.ModelAdmin):
    list_display = ("full_name", "device", "cpf", "rg", "signed_at")
    search_fields = ("full_name", "cpf", "rg", "device__name")
    readonly_fields = ("signature_preview", "signed_at", "updated_at")
    fields = (
        "device",
        "full_name",
        "birth_date",
        "cpf",
        "rg",
        "issuing_agency",
        "signature_preview",
        "signed_at",
        "updated_at",
    )

    @admin.display(description="Assinatura")
    def signature_preview(self, obj):
        if not obj.signature_image:
            return "—"
        return format_html(
            '<img src="data:image/png;base64,{}" style="max-height:140px;background:#f5f6f8;border:1px solid #d1d5db;border-radius:8px;" />',
            obj.signature_image,
        )


@admin.register(SignerModuleVersion)
class SignerModuleVersionAdmin(admin.ModelAdmin):
    list_display = ("version_code", "version_name", "apk_file", "updated_at")


@admin.register(SmsLog)
class SmsLogAdmin(admin.ModelAdmin):
    list_display = ("device", "sender", "sms_timestamp", "synced_at")
    search_fields = ("sender", "body")
    date_hierarchy = "sms_timestamp"


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = ("device", "source_app", "title", "posted_at", "synced_at")
    list_filter = ("source_app",)
    search_fields = ("title", "text", "source_app")
    date_hierarchy = "posted_at"

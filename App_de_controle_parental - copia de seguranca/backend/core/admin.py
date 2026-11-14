from django.contrib import admin

from .models import ChildDevice, NotificationLog, SiteRule, SmsLog


@admin.register(ChildDevice)
class ChildDeviceAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "device_identifier", "last_seen", "created_at")
    search_fields = ("name", "owner__username", "device_identifier")


@admin.register(SiteRule)
class SiteRuleAdmin(admin.ModelAdmin):
    list_display = ("domain", "device", "rule_type", "redirect_to", "is_active")
    list_filter = ("rule_type", "is_active")
    search_fields = ("domain", "redirect_to")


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

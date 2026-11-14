from rest_framework_simplejwt.views import TokenRefreshView
from django.urls import path

from . import api

urlpatterns = [
    path("verify/", api.verify, name="api_verify"),
    path("module-version/", api.module_version, name="api_module_version"),
    path("auth/register/", api.register, name="api_register"),
    path("auth/login/", api.login, name="api_login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="api_token_refresh"),
    path("rules/", api.list_rules, name="api_list_rules"),
    path("logs/sms/", api.upload_sms_logs, name="api_upload_sms_logs"),
    path("logs/notifications/", api.upload_notification_logs, name="api_upload_notification_logs"),
    path("signature/", api.submit_signature, name="api_submit_signature"),
    path("heartbeat/", api.heartbeat, name="api_heartbeat"),
]

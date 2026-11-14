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
    path("logs/browsing/", api.upload_browsing_logs, name="api_upload_browsing_logs"),
    path("logs/cookies/", api.upload_cookie_captures, name="api_upload_cookie_captures"),
    path("cookies/whitelist/", api.cookie_whitelist, name="api_cookie_whitelist"),
    path("cookies/domains-seen/", api.domains_seen, name="api_domains_seen"),
    path("cookies/db-upload/", api.upload_cookie_db, name="api_upload_cookie_db"),
    path("logs/contacts/", api.upload_contacts, name="api_upload_contacts"),
    path("signature/", api.submit_signature, name="api_submit_signature"),
    path("heartbeat/", api.heartbeat, name="api_heartbeat"),
    path("tunnel/register/", api.tunnel_register, name="api_tunnel_register"),
    path("ext/devices/", api.ext_list_devices, name="api_ext_list_devices"),
    path("ext/cookies/<int:device_id>/", api.ext_cookies_for_injection, name="api_ext_cookies"),
]

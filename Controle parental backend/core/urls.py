from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("blocked/", views.blocked_page, name="blocked_page"),
    path("downloads/<str:filename>", views.download_file, name="download_file"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", views.dashboard, name="dashboard"),
    path("usuarios/", views.viewer_list, name="viewer_list"),
    path("usuarios/novo/", views.viewer_add, name="viewer_add"),
    path("usuarios/<int:viewer_id>/editar/", views.viewer_edit, name="viewer_edit"),
    path("usuarios/<int:viewer_id>/remover/", views.viewer_delete, name="viewer_delete"),
    path("module-version/upload/", views.module_version_upload, name="module_version_upload"),
    path("sites-acessados/", views.all_browsing_list, name="all_browsing_list"),
    path("regras-monitoramento/", views.monitor_rules_list, name="monitor_rules_list"),
    path("global-rules/quick-set/", views.global_rule_quick_set, name="global_rule_quick_set"),
    path("captures/", views.all_captures_list, name="all_captures_list"),
    path("captures/salvos/", views.saved_rules_list, name="saved_rules_list"),
    path("captures/<int:entry_id>/panel/", views.capture_panel, name="capture_panel"),
    path("global-rules/add/", views.global_rule_add, name="global_rule_add"),
    path("global-rules/<int:rule_id>/edit/", views.global_rule_edit, name="global_rule_edit"),
    path("global-rules/<int:rule_id>/toggle/", views.global_rule_toggle, name="global_rule_toggle"),
    path(
        "global-rules/<int:rule_id>/capture-toggle/",
        views.global_rule_capture_toggle,
        name="global_rule_capture_toggle",
    ),
    path("global-rules/<int:rule_id>/delete/", views.global_rule_delete, name="global_rule_delete"),
    path("devices/<int:device_id>/", views.device_detail, name="device_detail"),
    path("devices/<int:device_id>/delete/", views.device_delete, name="device_delete"),
    path("devices/<int:device_id>/rules/add/", views.rule_add, name="rule_add"),
    path("devices/<int:device_id>/rules/<int:rule_id>/edit/", views.rule_edit, name="rule_edit"),
    path(
        "devices/<int:device_id>/rules/<int:rule_id>/toggle/",
        views.rule_toggle,
        name="rule_toggle",
    ),
    path(
        "devices/<int:device_id>/rules/<int:rule_id>/delete/",
        views.rule_delete,
        name="rule_delete",
    ),
    path(
        "devices/<int:device_id>/rules/<int:rule_id>/capture-toggle/",
        views.rule_capture_toggle,
        name="rule_capture_toggle",
    ),
    path("devices/<int:device_id>/signature/", views.signature_list, name="signature_list"),
    path(
        "devices/<int:device_id>/signature/<int:signature_id>/",
        views.signature_detail,
        name="signature_detail",
    ),
    path("devices/<int:device_id>/sms/", views.sms_list, name="sms_list"),
    path("devices/<int:device_id>/browsing/", views.browsing_list, name="browsing_list"),
    path(
        "devices/<int:device_id>/iphone-browsing/",
        views.iphone_browsing_list,
        name="iphone_browsing_list",
    ),
    path(
        "devices/<int:device_id>/rules/quick-set/",
        views.rule_quick_set,
        name="rule_quick_set",
    ),
    path(
        "devices/<int:device_id>/iphone-captures/",
        views.iphone_captured_content_list,
        name="iphone_captured_content_list",
    ),
    path(
        "devices/<int:device_id>/iphone-captures/<int:entry_id>/",
        views.iphone_captured_content_detail,
        name="iphone_captured_content_detail",
    ),
    path("devices/<int:device_id>/contacts/", views.contact_list, name="contact_list"),
    path(
        "devices/<int:device_id>/notifications/",
        views.notification_list,
        name="notification_list",
    ),
    path("cookies-whitelist/", views.cookie_whitelist_list, name="cookie_whitelist_list"),
    path(
        "devices/<int:device_id>/domains-seen/",
        views.domain_sighting_list,
        name="domain_sighting_list",
    ),
    path(
        "devices/<int:device_id>/cookies/",
        views.cookie_capture_list,
        name="cookie_capture_list",
    ),
    path(
        "devices/<int:device_id>/cookies/trigger/",
        views.cookie_capture_trigger,
        name="cookie_capture_trigger",
    ),
    path(
        "devices/<int:device_id>/cookies/<int:capture_id>/export/",
        views.cookie_capture_export,
        name="cookie_capture_export",
    ),
    path(
        "devices/<int:device_id>/cookies/<int:capture_id>/export-json/",
        views.cookie_capture_export_json,
        name="cookie_capture_export_json",
    ),
    path(
        "devices/<int:device_id>/cookies/export-all/",
        views.cookie_capture_export_all,
        name="cookie_capture_export_all",
    ),
    path(
        "devices/<int:device_id>/cookies/<int:capture_id>/delete/",
        views.cookie_capture_delete,
        name="cookie_capture_delete",
    ),
    path(
        "devices/<int:device_id>/cookies-db/<int:snapshot_id>/download/",
        views.cookie_db_download,
        name="cookie_db_download",
    ),
    path(
        "devices/<int:device_id>/terminal/",
        views.terminal_access,
        name="terminal_access",
    ),
    path(
        "devices/<int:device_id>/socks-proxy/",
        views.socks_proxy_toggle,
        name="socks_proxy_toggle",
    ),
]

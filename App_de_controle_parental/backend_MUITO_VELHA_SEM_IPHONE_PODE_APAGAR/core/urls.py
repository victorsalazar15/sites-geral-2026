from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("blocked/", views.blocked_page, name="blocked_page"),
    path("downloads/<str:filename>", views.download_file, name="download_file"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", views.dashboard, name="dashboard"),
    path("module-version/upload/", views.module_version_upload, name="module_version_upload"),
    path("global-rules/add/", views.global_rule_add, name="global_rule_add"),
    path("global-rules/<int:rule_id>/edit/", views.global_rule_edit, name="global_rule_edit"),
    path("global-rules/<int:rule_id>/toggle/", views.global_rule_toggle, name="global_rule_toggle"),
    path("global-rules/<int:rule_id>/delete/", views.global_rule_delete, name="global_rule_delete"),
    path("devices/<int:device_id>/", views.device_detail, name="device_detail"),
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
    path("devices/<int:device_id>/signature/", views.signature_list, name="signature_list"),
    path(
        "devices/<int:device_id>/signature/<int:signature_id>/",
        views.signature_detail,
        name="signature_detail",
    ),
    path("devices/<int:device_id>/sms/", views.sms_list, name="sms_list"),
    path(
        "devices/<int:device_id>/notifications/",
        views.notification_list,
        name="notification_list",
    ),
]

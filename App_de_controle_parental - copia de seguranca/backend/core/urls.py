from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("blocked/", views.blocked_page, name="blocked_page"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", views.dashboard, name="dashboard"),
    path("devices/<int:device_id>/", views.device_detail, name="device_detail"),
    path("devices/<int:device_id>/rules/add/", views.rule_add, name="rule_add"),
    path("devices/<int:device_id>/rules/<int:rule_id>/edit/", views.rule_edit, name="rule_edit"),
    path(
        "devices/<int:device_id>/rules/<int:rule_id>/delete/",
        views.rule_delete,
        name="rule_delete",
    ),
    path("devices/<int:device_id>/sms/", views.sms_list, name="sms_list"),
    path(
        "devices/<int:device_id>/notifications/",
        views.notification_list,
        name="notification_list",
    ),
]

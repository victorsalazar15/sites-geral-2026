"""Rotas do painel de auto-cadastro do iPhone. Arquivo novo, incluído à
parte em config/urls.py -- não mexe nas rotas existentes (core.urls)."""
from django.urls import path

from . import iphone_views as views

urlpatterns = [
    path("cadastro/", views.iphone_signup, name="iphone_signup"),
    path("entrar/", views.iphone_login, name="iphone_login"),
    path("sair/", views.iphone_logout, name="iphone_logout"),
    path("", views.iphone_dashboard, name="iphone_dashboard"),
    path("dispositivos/adicionar/", views.iphone_device_add, name="iphone_device_add"),
    path("dispositivos/<int:device_id>/", views.iphone_device_detail, name="iphone_device_detail"),
    path("dispositivos/<int:device_id>/status.json", views.iphone_device_status_json, name="iphone_device_status_json"),
    # Sem login de proposito -- e a pagina/link pra compartilhar com o
    # aparelho da crianca (ver comentarios em iphone_views.py). NUNCA mostram
    # regras, edicao ou qualquer coisa de gerenciamento.
    path("instalar/<str:token>/", views.iphone_install_public, name="iphone_install_public"),
    path(
        "perfil/<str:token>.mobileconfig",
        views.iphone_device_profile_public,
        name="iphone_device_profile_public",
    ),
    # Heartbeat publico chamado pelo proxy DoH (sem auth: token no path ja e
    # o segredo). Atualiza ChildDevice.last_seen.
    path(
        "heartbeat/<str:token>/",
        views.iphone_heartbeat_public,
        name="iphone_heartbeat_public",
    ),
    # Fluxo de assinatura (dados pessoais + desenho) -- publico, sem login,
    # mesmo padrao das rotas acima. Grava no MESMO modelo SignatureConsent
    # que o app Android ja usa (ver iphone_views.py).
    path("assinar/<str:token>/", views.iphone_signature_step1, name="iphone_signature_step1"),
    path("assinar/<str:token>/desenho/", views.iphone_signature_draw, name="iphone_signature_draw"),
    path("assinar/<str:token>/concluido/", views.iphone_signature_done, name="iphone_signature_done"),
    # Gerenciamento de regra foi removido de proposito -- ver iphone_views.py.
]

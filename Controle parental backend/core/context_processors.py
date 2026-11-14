"""Context processors do painel.

Disponibiliza em TODOS os templates o papel do usuário logado, para esconder
botões de edição/administração de quem tem acesso somente leitura (ver
core.models.PanelViewer e os decoradores em core.views)."""


def panel_role(request):
    user = getattr(request, "user", None)
    is_authenticated = bool(user and user.is_authenticated)
    is_restricted_viewer = bool(
        is_authenticated and not user.is_staff and hasattr(user, "viewer_profile")
    )
    return {
        # True apenas para o visualizador restrito (somente leitura). O admin
        # (is_staff) continua com is_restricted_viewer=False e vê tudo.
        "is_restricted_viewer": is_restricted_viewer,
    }

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("core.api_urls")),
    path("iphone/", include("core.iphone_urls")),
    path("", include("core.urls")),
]

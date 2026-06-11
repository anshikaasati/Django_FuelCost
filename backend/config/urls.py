"""Root URL configuration."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from api.views import HealthCheckView

urlpatterns = [
    # Admin (keep for dev convenience; lock down in production via ALLOWED_HOSTS)
    path("admin/", admin.site.urls),
    # Versioned API
    path("api/v1/", include("api.urls", namespace="api")),
    # Health check
    path("health/", HealthCheckView.as_view(), name="health-check"),
    # OpenAPI schema + UIs
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/schema/swagger-ui/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "api/schema/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
]

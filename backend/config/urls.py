"""
Root URL configuration.

Routes:
  /api/v1/          → api.urls (versioned API namespace)
  /api/schema/      → drf-spectacular OpenAPI JSON schema
  /api/schema/swagger-ui/ → Swagger UI
  /api/schema/redoc/      → ReDoc UI
  /health/          → api.views.HealthCheckView
  /admin/           → Django admin (disabled in production via settings)
"""

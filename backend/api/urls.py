"""URL patterns for the api app."""

from django.urls import path

from api.views import RouteOptimizeView

app_name = "api"

urlpatterns = [
    path(
        "routes/optimize/",
        RouteOptimizeView.as_view(),
        name="route-optimize",
    ),
]

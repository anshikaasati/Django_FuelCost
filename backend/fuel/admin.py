"""Django admin for the fuel app."""

from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from .models import FuelStation


@admin.register(FuelStation)
class FuelStationAdmin(GISModelAdmin):
    list_display = (
        "id",
        "truckstop_name",
        "city",
        "state",
        "retail_price",
        "latitude",
        "longitude",
    )
    list_filter = ("state",)
    search_fields = ("truckstop_name", "city", "address")
    ordering = ("retail_price",)
    readonly_fields = ("geom", "created_at", "updated_at")
    list_per_page = 50

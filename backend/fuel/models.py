"""
FuelStation model.

Design notes
------------
* Primary key is the OPIS Truckstop ID (integer) — preserves the upstream
  identifier and allows idempotent re-imports via ``ignore_conflicts=True``.
* ``geom`` is a derived field: it is always rebuilt from (latitude, longitude)
  on every ``save()``.  The lat/lon floats are kept as the source of truth
  so that the model is readable without PostGIS tooling.
* ``retail_price`` uses NUMERIC(10, 4) — the CSV contains prices with up to
  8 significant decimal digits (e.g. 3.00733333), stored at 4dp after rounding
  during import. This is sufficient precision for cost calculations.
* Indexes:
    - GIST on ``geom``  → spatial proximity queries (ST_DWithin, ST_Distance)
    - B-tree on ``state`` → filter by state
    - B-tree on ``retail_price`` → sort cheapest-first
    - Composite (state, retail_price) → combined filter + sort
"""

from __future__ import annotations

from django.contrib.gis.db import models as gis_models
from django.contrib.gis.geos import Point
from django.db import models


class FuelStation(models.Model):
    """A retail fuel stop truckstop location from the OPIS dataset."""

    # OPIS Truckstop ID is used as the natural PK to enable idempotent imports.
    id = models.IntegerField(primary_key=True)

    truckstop_name = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2, db_index=True)

    # Price with sufficient precision; raw CSV values are averaged and rounded.
    retail_price = models.DecimalField(max_digits=10, decimal_places=4, db_index=True)

    # Coordinates — source of truth; geom is derived.
    latitude = models.FloatField()
    longitude = models.FloatField()

    # PostGIS geometry column — GIST-indexed for fast spatial queries.
    geom = gis_models.PointField(srid=4326, spatial_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = gis_models.Manager()  # GeoManager for spatial QuerySet support

    class Meta:
        indexes = [
            models.Index(fields=["state", "retail_price"], name="idx_state_price"),
        ]
        verbose_name = "Fuel Station"
        verbose_name_plural = "Fuel Stations"
        ordering = ["retail_price"]

    def save(self, *args: object, **kwargs: object) -> None:
        """Rebuild PostGIS Point from lat/lon on every save."""
        self.geom = Point(self.longitude, self.latitude, srid=4326)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.truckstop_name} ({self.city}, {self.state})"

    def __repr__(self) -> str:
        return (
            f"<FuelStation id={self.id} name={self.truckstop_name!r} "
            f"price={self.retail_price} state={self.state}>"
        )

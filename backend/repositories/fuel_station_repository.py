"""
FuelStation Repository.

Single source of all FuelStation ORM queries.
Views and services receive plain dataclasses — never raw ORM instances.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from decimal import Decimal

from django.contrib.gis.geos import LineString
from django.contrib.gis.measure import D

from fuel.models import FuelStation

logger = logging.getLogger("repositories")

METRES_PER_MILE = 1609.344


@dataclass(frozen=True, slots=True)
class StationOnRoute:
    """Lightweight DTO representing a fuel station candidate."""

    station_id: int
    truckstop_name: str
    city: str
    state: str
    retail_price: Decimal
    latitude: float
    longitude: float
    # Populated later by FuelOptimizer._project_stations_onto_route()
    distance_from_start: float = 0.0


class FuelStationRepository:
    """
    Data-access layer for FuelStation geospatial queries.

    All spatial distance calculations are pushed into PostGIS, which uses
    the GIST index on ``fuel_fuelstation.geom`` to perform R-tree pruning
    before the exact distance check — turning an O(N) scan into an
    O(log N + k) lookup where k is the result set size.
    """

    # ────────────────────────────────────────────────────────────────────────
    # Public query methods
    # ────────────────────────────────────────────────────────────────────────

    def find_stations_near_route(
        self,
        route_linestring: LineString,
        buffer_miles: float = 5.0,
    ) -> list[StationOnRoute]:
        """
        Return all fuel stations within *buffer_miles* of the route geometry.

        Query executed in PostgreSQL:

            SELECT ... FROM fuel_fuelstation
            WHERE ST_DWithin(
                geom::geography,
                ST_GeomFromText(<route_wkt>, 4326)::geography,
                <buffer_metres>
            )
            ORDER BY retail_price ASC;

        Geography cast ensures accurate spheroidal distance in metres
        rather than planar degree-based distance.

        Parameters
        ----------
        route_linestring : LineString (SRID 4326, lon/lat order)
        buffer_miles     : search corridor half-width in miles

        Returns
        -------
        list of StationOnRoute, sorted by retail_price ascending.
        distance_from_start is set to 0.0 — caller projects stations after.
        """
        buffer_m = buffer_miles * METRES_PER_MILE

        qs = (
            FuelStation.objects.filter(
                geom__distance_lte=(route_linestring, D(m=buffer_m))
            )
            .only(
                "id",
                "truckstop_name",
                "city",
                "state",
                "retail_price",
                "latitude",
                "longitude",
            )
            .order_by("retail_price")
        )

        stations = [
            StationOnRoute(
                station_id=s.id,
                truckstop_name=s.truckstop_name,
                city=s.city,
                state=s.state,
                retail_price=s.retail_price,
                latitude=s.latitude,
                longitude=s.longitude,
            )
            for s in qs
        ]

        logger.info(
            "stations_near_route",
            extra={
                "buffer_miles": buffer_miles,
                "count": len(stations),
            },
        )
        return stations

    def get_by_id(self, station_id: int) -> StationOnRoute | None:
        """Fetch a single station by OPIS ID. Returns None if not found."""
        try:
            s = FuelStation.objects.get(pk=station_id)
        except FuelStation.DoesNotExist:
            return None

        return StationOnRoute(
            station_id=s.id,
            truckstop_name=s.truckstop_name,
            city=s.city,
            state=s.state,
            retail_price=s.retail_price,
            latitude=s.latitude,
            longitude=s.longitude,
        )

    def count(self) -> int:
        """Total number of fuel stations in the database."""
        return FuelStation.objects.count()

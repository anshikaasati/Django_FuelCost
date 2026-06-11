"""
Route orchestration service.

Coordinates all dependencies to produce a complete route optimization result:
  1. Check Redis route cache (RouteRepository)
  2. Geocode start/finish (Nominatim, Redis-cached)
  3. Fetch route from ORS (ORSClient, Redis-cached)
  4. Query stations near route corridor (FuelStationRepository + PostGIS)
  5. Project stations onto route polyline (FuelOptimizer)
  6. Run greedy optimization (FuelOptimizer)
  7. Build GeoJSON response
  8. Cache and return result
"""
from __future__ import annotations

import hashlib
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.contrib.gis.geos import LineString
from django.core.cache import cache

from repositories.fuel_station_repository import FuelStationRepository
from repositories.route_repository import RouteRepository
from routing.geocoding import GeocodingError
from routing.ors_client import ORSClient, RouteResult
from services.fuel_optimizer import FuelOptimizer, FuelStop

logger = logging.getLogger("services")

_NOMINATIM_SEARCH = "https://nominatim.openstreetmap.org/search"
_USER_AGENT = "FuelRouteOptimizer/1.0 (contact@example.com)"


class LocationGeocodingError(Exception):
    """Raised when a user-supplied location string cannot be geocoded."""


# ────────────────────────────────────────────────────────────────────────────
# Result DTO
# ────────────────────────────────────────────────────────────────────────────


@dataclass
class RouteOptimizationResult:
    """Full response payload from a route optimization request."""

    distance_miles: float
    duration_hours: float
    total_fuel_cost: float
    fuel_stops: list[FuelStop]
    route_geojson: dict[str, Any]

    def to_dict(self) -> dict:
        return {
            "distance_miles": self.distance_miles,
            "duration_hours": self.duration_hours,
            "total_fuel_cost": self.total_fuel_cost,
            "fuel_stops": [s.to_dict() for s in self.fuel_stops],
            "route_geojson": self.route_geojson,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "RouteOptimizationResult":
        return cls(
            distance_miles=d["distance_miles"],
            duration_hours=d["duration_hours"],
            total_fuel_cost=d["total_fuel_cost"],
            fuel_stops=[FuelStop.from_dict(s) for s in d["fuel_stops"]],
            route_geojson=d["route_geojson"],
        )


# ────────────────────────────────────────────────────────────────────────────
# Service
# ────────────────────────────────────────────────────────────────────────────


class RouteService:
    """
    High-level orchestrator for route + fuel optimization.

    Dependencies are injected to facilitate testing.
    """

    def __init__(
        self,
        ors_client: ORSClient | None = None,
        station_repo: FuelStationRepository | None = None,
        route_repo: RouteRepository | None = None,
        optimizer: FuelOptimizer | None = None,
    ) -> None:
        self._ors = ors_client or ORSClient()
        self._station_repo = station_repo or FuelStationRepository()
        self._route_repo = route_repo or RouteRepository()
        self._optimizer = optimizer or FuelOptimizer(
            vehicle_range_miles=settings.VEHICLE_RANGE_MILES,
            mpg=settings.VEHICLE_MPG,
        )
        self._buffer_miles: float = settings.STATION_BUFFER_MILES

    # ────────────────────────────────────────────────────────────────────────
    # Public API
    # ────────────────────────────────────────────────────────────────────────

    def optimize_route(
        self, start_str: str, finish_str: str
    ) -> RouteOptimizationResult:
        """
        Return the full optimization result for the given start/finish.

        Raises
        ------
        LocationGeocodingError — if start or finish cannot be resolved.
        RoutingAPIError        — if ORS returns an error.
        OptimizationError      — if the route has an unreachable gap.
        """
        # Step 1: Route-level cache
        cached = self._route_repo.get_cached_result(start_str, finish_str)
        if cached is not None:
            return cached

        # Step 2: Geocode start / finish
        start_coords = self._geocode_location(start_str)
        finish_coords = self._geocode_location(finish_str)

        logger.info(
            "route_geocoded",
            extra={
                "start": start_str,
                "start_coords": start_coords,
                "finish": finish_str,
                "finish_coords": finish_coords,
            },
        )

        # Step 3: Fetch route from ORS (1 API call, Redis-cached)
        route: RouteResult = self._ors.get_route(start_coords, finish_coords)

        # Step 4: Build PostGIS LineString for spatial corridor query
        # ORS returns (lon, lat); LineString expects (lon, lat) — already correct
        route_line = LineString(route.geometry, srid=4326)

        # Step 5: Find candidate stations within buffer
        raw_stations = self._station_repo.find_stations_near_route(
            route_line, buffer_miles=self._buffer_miles
        )

        # Step 6: Project stations onto route to get distance_from_start
        stations = self._optimizer.project_stations_onto_route(
            route.geometry, raw_stations
        )

        # Step 7: Run greedy optimization
        fuel_stops, total_cost = self._optimizer.optimize(
            stations, route.distance_miles
        )

        # Step 8: Build GeoJSON
        route_geojson = self._build_geojson(route)

        result = RouteOptimizationResult(
            distance_miles=route.distance_miles,
            duration_hours=route.duration_hours,
            total_fuel_cost=total_cost,
            fuel_stops=fuel_stops,
            route_geojson=route_geojson,
        )

        # Step 9: Cache the result
        self._route_repo.cache_result(start_str, finish_str, result)

        return result

    # ────────────────────────────────────────────────────────────────────────
    # Private helpers
    # ────────────────────────────────────────────────────────────────────────

    def _geocode_location(self, location_str: str) -> tuple[float, float]:
        """
        Geocode a free-text US location string → (lat, lon).

        Results are cached in Redis (TTL = settings.GEOCODE_CACHE_TTL).
        Uses Nominatim with a countrycodes=us filter.

        Raises LocationGeocodingError if Nominatim returns no results.
        """
        key = self._geocode_cache_key(location_str)
        cached = cache.get(key)
        if cached is not None:
            return tuple(cached)  # type: ignore[return-value]

        # Try Nominatim first
        try:
            params = urllib.parse.urlencode(
                {
                    "q": location_str,
                    "format": "json",
                    "limit": 1,
                    "countrycodes": "us",
                    "addressdetails": 0,
                }
            )
            url = f"{_NOMINATIM_SEARCH}?{params}"
            req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data: list[dict] = json.loads(resp.read().decode("utf-8"))
            if not data:
                raise LocationGeocodingError(f"Location not found on Nominatim: '{location_str}'")
            coords = (float(data[0]["lat"]), float(data[0]["lon"]))
            cache.set(key, list(coords), timeout=settings.GEOCODE_CACHE_TTL)
            return coords
        except Exception as exc:
            # Fall back to local geocoding cache file
            logger.info(
                "nominatim_failed_falling_back_to_file",
                extra={"location": location_str, "error": str(exc)},
            )
            try:
                with open(settings.GEOCODING_CACHE_FILE, "r", encoding="utf-8") as f:
                    file_cache = json.load(f)
                norm_key = location_str.strip()
                coords_list = file_cache.get(norm_key)
                if not coords_list:
                    # Case-insensitive check
                    norm_key_lower = norm_key.lower()
                    for k, v in file_cache.items():
                        if k.lower() == norm_key_lower:
                            coords_list = v
                            break
                if coords_list:
                    coords = (float(coords_list[0]), float(coords_list[1]))
                    cache.set(key, list(coords), timeout=settings.GEOCODE_CACHE_TTL)
                    return coords
            except Exception as file_exc:
                logger.error("local_cache_fallback_failed", extra={"error": str(file_exc)})

            # If fallback fails too, raise original geocoding exception
            raise LocationGeocodingError(
                f"Could not geocode '{location_str}': {exc}"
            ) from exc

    @staticmethod
    def _geocode_cache_key(location_str: str) -> str:
        digest = hashlib.sha256(location_str.lower().strip().encode()).hexdigest()
        return f"geocode:location:{digest}"

    @staticmethod
    def _build_geojson(route: RouteResult) -> dict[str, Any]:
        """
        Wrap the route geometry in a GeoJSON FeatureCollection.

        Coordinate order in GeoJSON is [longitude, latitude] — ORS already
        returns (lon, lat) pairs.
        """
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": list(route.geometry),
                    },
                    "properties": {
                        "distance_miles": route.distance_miles,
                        "duration_hours": route.duration_hours,
                    },
                }
            ],
        }

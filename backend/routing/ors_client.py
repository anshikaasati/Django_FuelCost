"""
OpenRouteService (ORS) client.

Makes a single POST /v2/directions/driving-car call to fetch:
  - Route geometry (decoded from ORS-encoded polyline)
  - Total distance in metres
  - Total duration in seconds

Cache strategy
--------------
Cache key = SHA-256 of "{lon_start},{lat_start}:{lon_end},{lat_end}" (6dp).
Backend    = Django default cache (Redis).
TTL        = settings.ORS_CACHE_TTL (default: 86400 s = 24 h).

Exceptions
----------
RoutingAPIError        — base; raised on HTTP 4xx/5xx
RoutingAPITimeoutError — raised on connection or read timeout (subclass of above)
GeocodingError         — raised when start/finish cannot be geocoded (from geocoding.py)
"""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field

import httpx
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger("routing")

METRES_PER_MILE = 1609.344


# ────────────────────────────────────────────────────────────────────────────
# Exceptions
# ────────────────────────────────────────────────────────────────────────────


class RoutingAPIError(Exception):
    """Raised when the ORS API returns an error response."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class RoutingAPITimeoutError(RoutingAPIError):
    """Raised when the ORS API does not respond within the configured timeout."""


# ────────────────────────────────────────────────────────────────────────────
# Data transfer object
# ────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class RouteResult:
    """Decoded result from a single ORS directions call."""

    # List of (longitude, latitude) coordinate pairs along the route.
    geometry: list[tuple[float, float]]
    distance_m: float          # total route distance in metres
    duration_s: float          # total route duration in seconds

    @property
    def distance_miles(self) -> float:
        return round(self.distance_m / METRES_PER_MILE, 2)

    @property
    def duration_hours(self) -> float:
        return round(self.duration_s / 3600, 2)

    def to_dict(self) -> dict:
        return {
            "geometry": self.geometry,
            "distance_m": self.distance_m,
            "duration_s": self.duration_s,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RouteResult":
        return cls(
            geometry=[tuple(c) for c in data["geometry"]],
            distance_m=data["distance_m"],
            duration_s=data["duration_s"],
        )


# ────────────────────────────────────────────────────────────────────────────
# Client
# ────────────────────────────────────────────────────────────────────────────


class ORSClient:
    """
    Thin wrapper around the ORS v2 Directions API (driving-car profile).

    Instantiated once per request in RouteService; cached responses are
    returned without making any HTTP calls.
    """

    _DIRECTIONS_PATH = "/v2/directions/driving-car/geojson"
    _CONNECT_TIMEOUT = 10.0   # seconds
    _READ_TIMEOUT = 30.0      # seconds

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        self._api_key = api_key or settings.ORS_API_KEY
        self._base_url = (base_url or settings.ORS_BASE_URL).rstrip("/")
        self._cache_ttl: int = settings.ORS_CACHE_TTL

    # ────────────────────────────────────────────────────────────────────────
    # Public API
    # ────────────────────────────────────────────────────────────────────────

    def get_route(
        self,
        start_coords: tuple[float, float],   # (lat, lon)
        end_coords: tuple[float, float],      # (lat, lon)
    ) -> RouteResult:
        """
        Fetch or return cached route between start and end.

        Parameters
        ----------
        start_coords, end_coords : (latitude, longitude)

        Returns
        -------
        RouteResult with decoded geometry, distance, and duration.

        Raises
        ------
        RoutingAPIError on HTTP error.
        RoutingAPITimeoutError on timeout.
        """
        cache_key = self._build_cache_key(start_coords, end_coords)
        cached = cache.get(cache_key)
        if cached is not None:
            logger.info(
                "ors_cache_hit",
                extra={"start": start_coords, "end": end_coords},
            )
            return RouteResult.from_dict(cached)

        result = self._call_ors(start_coords, end_coords)
        cache.set(cache_key, result.to_dict(), timeout=self._cache_ttl)
        logger.info(
            "ors_cache_miss",
            extra={
                "start": start_coords,
                "end": end_coords,
                "distance_miles": result.distance_miles,
            },
        )
        return result

    # ────────────────────────────────────────────────────────────────────────
    # Private helpers
    # ────────────────────────────────────────────────────────────────────────

    def _call_ors(
        self,
        start_coords: tuple[float, float],
        end_coords: tuple[float, float],
    ) -> RouteResult:
        """Make the actual HTTP call to ORS."""
        start_lat, start_lon = start_coords
        end_lat, end_lon = end_coords

        url = f"{self._base_url}{self._DIRECTIONS_PATH}"
        headers = {
            "Authorization": self._api_key,
            "Content-Type": "application/json",
            "Accept": "application/geo+json",
        }
        body = {
            "coordinates": [
                [start_lon, start_lat],   # ORS expects [lon, lat]
                [end_lon, end_lat],
            ],
            "format": "geojson",
            "instructions": False,
            "geometry_simplify": False,
        }

        try:
            with httpx.Client(
                timeout=httpx.Timeout(
                    connect=self._CONNECT_TIMEOUT,
                    read=self._READ_TIMEOUT,
                    write=5.0,
                    pool=5.0,
                )
            ) as client:
                response = client.post(url, headers=headers, json=body)
        except httpx.TimeoutException as exc:
            raise RoutingAPITimeoutError(
                f"ORS API timed out: {exc}"
            ) from exc
        except httpx.RequestError as exc:
            raise RoutingAPIError(f"ORS request failed: {exc}") from exc

        if response.status_code != 200:
            raise RoutingAPIError(
                f"ORS API returned {response.status_code}: {response.text[:500]}",
                status_code=response.status_code,
            )

        return self._parse_response(response.json())

    def _parse_response(self, data: dict) -> RouteResult:
        """Extract geometry, distance, and duration from ORS GeoJSON response."""
        try:
            feature = data["features"][0]
            props = feature["properties"]
            summary = props["summary"]

            # Geometry is already decoded as GeoJSON (lon, lat) pairs
            coords: list[tuple[float, float]] = [
                (c[0], c[1])  # (lon, lat)
                for c in feature["geometry"]["coordinates"]
            ]

            return RouteResult(
                geometry=coords,
                distance_m=float(summary["distance"]),
                duration_s=float(summary["duration"]),
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise RoutingAPIError(
                f"Unexpected ORS response format: {exc}"
            ) from exc

    @staticmethod
    def _build_cache_key(
        start: tuple[float, float],
        end: tuple[float, float],
    ) -> str:
        """Deterministic, collision-resistant cache key for a route pair."""
        raw = f"{start[0]:.6f},{start[1]:.6f}:{end[0]:.6f},{end[1]:.6f}"
        digest = hashlib.sha256(raw.encode()).hexdigest()
        return f"ors:route:{digest}"

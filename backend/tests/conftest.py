"""
Shared pytest fixtures for the fuel route optimization backend.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Generator
from unittest.mock import MagicMock, patch

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from repositories.fuel_station_repository import StationOnRoute
from routing.ors_client import RouteResult
from services.fuel_optimizer import FuelOptimizer, FuelStop


# ────────────────────────────────────────────────────────────────────────────
# API client
# ────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def api_client() -> APIClient:
    """Unauthenticated DRF test client."""
    return APIClient()


# ────────────────────────────────────────────────────────────────────────────
# Domain fixtures (no DB)
# ────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def sample_stations() -> list[StationOnRoute]:
    """
    A small set of mock stations sorted along a synthetic 900-mile route.
    Prices vary so the optimizer is forced to make meaningful choices.
    """
    return [
        StationOnRoute(
            station_id=1,
            truckstop_name="Cheap Stop A",
            city="Springfield",
            state="IL",
            retail_price=Decimal("2.80"),
            latitude=39.5,
            longitude=-89.5,
            distance_from_start=150.0,
        ),
        StationOnRoute(
            station_id=2,
            truckstop_name="Expensive Stop B",
            city="Bloomington",
            state="IL",
            retail_price=Decimal("4.20"),
            latitude=40.5,
            longitude=-88.9,
            distance_from_start=300.0,
        ),
        StationOnRoute(
            station_id=3,
            truckstop_name="Cheap Stop C",
            city="Kankakee",
            state="IL",
            retail_price=Decimal("2.60"),
            latitude=41.1,
            longitude=-87.9,
            distance_from_start=430.0,
        ),
        StationOnRoute(
            station_id=4,
            truckstop_name="Mid Stop D",
            city="Gary",
            state="IN",
            retail_price=Decimal("3.10"),
            latitude=41.6,
            longitude=-87.3,
            distance_from_start=610.0,
        ),
        StationOnRoute(
            station_id=5,
            truckstop_name="Cheap Stop E",
            city="Merrillville",
            state="IN",
            retail_price=Decimal("2.70"),
            latitude=41.5,
            longitude=-87.3,
            distance_from_start=780.0,
        ),
    ]


@pytest.fixture
def optimizer() -> FuelOptimizer:
    """FuelOptimizer with default vehicle specs."""
    return FuelOptimizer(vehicle_range_miles=500.0, mpg=10.0)


# ────────────────────────────────────────────────────────────────────────────
# Mock ORS route result
# ────────────────────────────────────────────────────────────────────────────

MOCK_ROUTE_COORDS: list[tuple[float, float]] = [
    (-96.8, 32.8),   # Dallas approx (lon, lat)
    (-92.0, 35.5),
    (-89.5, 38.0),
    (-87.6, 41.8),   # Chicago approx
]


@pytest.fixture
def mock_route_result() -> RouteResult:
    """A synthetic RouteResult for Dallas → Chicago (~967 miles)."""
    return RouteResult(
        geometry=MOCK_ROUTE_COORDS,
        distance_m=1_557_230.0,   # ~967.3 miles
        duration_s=54_720.0,       # ~15.2 hours
    )


@pytest.fixture
def mock_ors_client(mock_route_result: RouteResult) -> MagicMock:
    """ORSClient mock that returns mock_route_result."""
    mock = MagicMock()
    mock.get_route.return_value = mock_route_result
    return mock


# ────────────────────────────────────────────────────────────────────────────
# Cache isolation
# ────────────────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def locmem_cache() -> Generator[None, None, None]:
    """
    Replace Django's default Redis cache with locmem for test isolation.
    Applied to ALL tests automatically.
    """
    with override_settings(
        CACHES={
            "default": {
                "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            }
        }
    ):
        from django.core.cache import cache
        cache.clear()
        yield
        cache.clear()

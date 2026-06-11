\"\"\"
Integration tests for the route optimization API endpoint.
\"\"\"
from __future__ import annotations

from decimal import Decimal
from typing import Generator
from unittest.mock import MagicMock, patch
import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from services.route_service import RouteOptimizationResult, LocationGeocodingError
from services.fuel_optimizer import FuelStop, OptimizationError
from routing.ors_client import RoutingAPIError


@pytest.mark.django_db
class TestRouteOptimizeEndpoint:
    @pytest.fixture(autouse=True)
    def setup_url(self) -> None:
        self.url = reverse("api:route-optimize")

    @patch("api.views.RouteService")
    def test_successful_optimize_response(self, mock_service_class, api_client: APIClient) -> None:
        \"\"\"POST {"start": "Dallas, TX", "finish": "Chicago, IL"} returns HTTP 200 and optimized route details.\"\"\"
        mock_instance = mock_service_class.return_value
        mock_instance.optimize_route.return_value = RouteOptimizationResult(
            distance_miles=967.3,
            duration_hours=15.2,
            total_fuel_cost=104.0,
            fuel_stops=[
                FuelStop(
                    name="Cheap Stop C",
                    city="Kankakee",
                    state="IL",
                    price=Decimal("2.60"),
                    distance_from_start=430.0,
                    gallons_bought=40.0,
                    segment_cost=104.0,
                )
            ],
            route_geojson={
                "type": "FeatureCollection",
                "features": []
            }
        )

        payload = {"start": "Dallas, TX", "finish": "Chicago, IL"}
        response = api_client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_200_OK
        data = response.data
        assert data["distance_miles"] == 967.3
        assert data["duration_hours"] == 15.2
        assert data["total_fuel_cost"] == 104.0
        assert len(data["fuel_stops"]) == 1
        assert data["fuel_stops"][0]["name"] == "Cheap Stop C"
        assert isinstance(data["route_geojson"], dict)

    def test_missing_start_field(self, api_client: APIClient) -> None:
        \"\"\"POST {"finish": "Chicago, IL"} asserts HTTP 400 with a validation error envelope.\"\"\"
        payload = {"finish": "Chicago, IL"}
        response = api_client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"] == "validation_error"
        assert "start" in response.data["field"]

    def test_blank_start_field(self, api_client: APIClient) -> None:
        \"\"\"POST {"start": "", "finish": "Chicago, IL"} asserts HTTP 400.\"\"\"
        payload = {"start": "", "finish": "Chicago, IL"}
        response = api_client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"] == "validation_error"
        assert response.data["field"] == "start"

    def test_start_equals_finish(self, api_client: APIClient) -> None:
        \"\"\"POST {"start": "Dallas, TX", "finish": "dallas, tx"} asserts HTTP 400.\"\"\"
        payload = {"start": "Dallas, TX", "finish": "dallas, tx"}
        response = api_client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error"] == "validation_error"
        assert response.data["field"] == "finish"

    @patch("api.views.RouteService")
    def test_ors_unavailable_returns_503(self, mock_service_class, api_client: APIClient) -> None:
        \"\"\"ORS mock raises RoutingAPIError. Asserts HTTP 503.\"\"\"
        mock_instance = mock_service_class.return_value
        mock_instance.optimize_route.side_effect = RoutingAPIError("ORS offline")

        payload = {"start": "Dallas, TX", "finish": "Chicago, IL"}
        response = api_client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert response.data["error"] == "routing_unavailable"

    @patch("api.views.RouteService")
    def test_ungeocodable_location_returns_422(self, mock_service_class, api_client: APIClient) -> None:
        \"\"\"LocationGeocodingError raised. Asserts HTTP 422.\"\"\"
        mock_instance = mock_service_class.return_value
        mock_instance.optimize_route.side_effect = LocationGeocodingError("Location not found")

        payload = {"start": "XYZZY NOWHERE LAND 99999", "finish": "Chicago, IL"}
        response = api_client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert response.data["error"] == "location_not_found"

    @patch("api.views.RouteService")
    def test_route_impossible_returns_422(self, mock_service_class, api_client: APIClient) -> None:
        \"\"\"OptimizationError raised. Asserts HTTP 422.\"\"\"
        mock_instance = mock_service_class.return_value
        mock_instance.optimize_route.side_effect = OptimizationError("No fuel station in range")

        payload = {"start": "Dallas, TX", "finish": "Chicago, IL"}
        response = api_client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert response.data["error"] == "route_impossible"


@pytest.mark.django_db
class TestHealthCheckEndpoint:
    @pytest.fixture(autouse=True)
    def setup_url(self) -> None:
        self.url = reverse("health-check")

    @patch("api.views.FuelStationRepository")
    @patch("django.core.cache.cache")
    def test_health_ok(self, mock_cache, mock_repo_class, api_client: APIClient) -> None:
        \"\"\"GET /health/ returns HTTP 200 when DB and Cache are healthy.\"\"\"
        mock_repo_instance = mock_repo_class.return_value
        mock_repo_instance.count.return_value = 100
        mock_cache.get.return_value = "pong"

        response = api_client.get(self.url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "ok"
        assert response.data["database"] == "ok"
        assert response.data["cache"] == "ok"
        assert response.data["stations"] == 100

    @patch("api.views.FuelStationRepository")
    @patch("django.db.connection.cursor")
    @patch("django.core.cache.cache")
    def test_health_degraded_on_db_error(self, mock_cache, mock_cursor, mock_repo_class, api_client: APIClient) -> None:
        \"\"\"GET /health/ returns HTTP 503 if database connection fails.\"\"\"
        mock_cursor.side_effect = Exception("DB Connection Refused")
        mock_cache.get.return_value = "pong"

        response = api_client.get(self.url)

        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert response.data["status"] == "degraded"
        assert response.data["database"] == "error"

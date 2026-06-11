\"\"\"
Tests for the FuelStationRepository PostGIS spatial queries.
\"\"\"
from __future__ import annotations

from decimal import Decimal
import pytest
from django.contrib.gis.geos import LineString

from fuel.models import FuelStation
from repositories.fuel_station_repository import FuelStationRepository, StationOnRoute


@pytest.mark.django_db
class TestFuelStationRepository:
    @pytest.fixture(autouse=True)
    def setup_repository(self) -> None:
        self.repo = FuelStationRepository()

    def _make_station(self, id: int, name: str, price: str, lat: float, lon: float) -> FuelStation:
        station = FuelStation(
            id=id,
            truckstop_name=name,
            address="123 Road",
            city="Test City",
            state="TX",
            retail_price=Decimal(price),
            latitude=lat,
            longitude=lon,
        )
        station.save()
        return station

    def test_find_stations_near_route_returns_nearby_only(self) -> None:
        \"\"\"Creates 3 stations: 2 within 5 miles of a route linestring, 1 far away. Asserts only 2 returned.\"\"\"
        # Route is a straight line along longitude -97.0 from latitude 32.0 to 33.0 (approx 69 miles)
        route = LineString((-97.0, 32.0), (-97.0, 33.0))

        # Station 1: directly on the route (lat 32.5, lon -97.0) -> dist = 0 miles (within 5 miles)
        self._make_station(1, "Nearby A", "3.10", 32.5, -97.0)

        # Station 2: slightly off route (lat 32.5, lon -97.05) -> approx 3 miles off (within 5 miles)
        self._make_station(2, "Nearby B", "2.90", 32.5, -97.05)

        # Station 3: far away (lat 35.0, lon -95.0) -> hundreds of miles off (outside 5 miles)
        self._make_station(3, "Far Away", "2.50", 35.0, -95.0)

        results = self.repo.find_stations_near_route(route, buffer_miles=5.0)

        assert len(results) == 2
        names = {s.truckstop_name for s in results}
        assert "Nearby A" in names
        assert "Nearby B" in names
        assert "Far Away" not in names

    def test_stations_ordered_by_price(self) -> None:
        \"\"\"Creates 3 stations all within the buffer. Asserts returned list is sorted by retail_price ascending.\"\"\"
        route = LineString((-97.0, 32.0), (-97.0, 33.0))

        self._make_station(1, "Exp A", "4.10", 32.5, -97.0)
        self._make_station(2, "Cheap B", "2.50", 32.6, -97.0)
        self._make_station(3, "Mid C", "3.20", 32.7, -97.0)

        results = self.repo.find_stations_near_route(route, buffer_miles=5.0)

        assert len(results) == 3
        # Check order of retail prices (cheapest first)
        assert results[0].truckstop_name == "Cheap B"
        assert results[1].truckstop_name == "Mid C"
        assert results[2].truckstop_name == "Exp A"
        assert [r.retail_price for r in results] == [Decimal("2.50"), Decimal("3.20"), Decimal("4.10")]

    def test_empty_result_when_no_stations_in_corridor(self) -> None:
        \"\"\"Route in Nevada desert with no stations in DB nearby. Asserts empty list returned (not an error).\"\"\"
        route = LineString((-115.0, 37.0), (-115.0, 38.0))
        # Add a station, but far away
        self._make_station(1, "Texas Station", "3.00", 32.5, -97.0)

        results = self.repo.find_stations_near_route(route, buffer_miles=5.0)
        assert len(results) == 0

    def test_count_returns_total_station_count(self) -> None:
        \"\"\"Creates 10 stations. Asserts count() == 10.\"\"\"
        for i in range(10):
            self._make_station(i + 1, f"Station {i}", "3.00", 32.0 + i * 0.1, -97.0)
        
        assert self.repo.count() == 10

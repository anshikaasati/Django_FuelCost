\"\"\"
Unit tests for FuelOptimizer service.

All tests use plain Python dataclasses (StationOnRoute) — no DB required.
\"\"\"
from __future__ import annotations

from decimal import Decimal
import pytest

from repositories.fuel_station_repository import StationOnRoute
from services.fuel_optimizer import FuelOptimizer, OptimizationError, FuelStop


class TestFuelOptimizerBasic:
    def test_direct_route_no_stop_needed(self, optimizer: FuelOptimizer) -> None:
        \"\"\"Route = 400 miles, full tank (500 mile range). Expects: no fuel stops, total_cost = 0.\"\"\"
        stations: list[StationOnRoute] = [
            StationOnRoute(
                station_id=1,
                truckstop_name="Station A",
                city="City A",
                state="ST",
                retail_price=Decimal("3.00"),
                latitude=0.0,
                longitude=0.0,
                distance_from_start=200.0,
            )
        ]
        stops, cost = optimizer.optimize(stations, total_distance_miles=400.0)
        assert len(stops) == 0
        assert cost == 0.0

    def test_single_stop_required(self, optimizer: FuelOptimizer) -> None:
        \"\"\"
        Route = 600 miles, one station at mile 300, price $3.00.
        Expects: one stop, gallons_bought = (600-500)/10 = 10, cost = $30.00.
        \"\"\"
        stations: list[StationOnRoute] = [
            StationOnRoute(
                station_id=1,
                truckstop_name="Station A",
                city="City A",
                state="ST",
                retail_price=Decimal("3.00"),
                latitude=0.0,
                longitude=0.0,
                distance_from_start=300.0,
            )
        ]
        stops, cost = optimizer.optimize(stations, total_distance_miles=600.0)
        assert len(stops) == 1
        assert stops[0].name == "Station A"
        assert pytest.approx(stops[0].gallons_bought) == 10.0
        assert pytest.approx(stops[0].segment_cost) == 30.00
        assert cost == 30.00

    def test_chooses_cheapest_station_within_range(self, optimizer: FuelOptimizer) -> None:
        \"\"\"
        Three stations at miles 200, 300, 400 with prices $4.00, $2.50, $3.50.
        Start at mile 0, destination at mile 700.
        Expects: optimizer buys at $2.50 station (cheapest within reach).
        \"\"\"
        stations: list[StationOnRoute] = [
            StationOnRoute(
                station_id=1,
                truckstop_name="Expensive A",
                city="City A",
                state="ST",
                retail_price=Decimal("4.00"),
                latitude=0.0,
                longitude=0.0,
                distance_from_start=200.0,
            ),
            StationOnRoute(
                station_id=2,
                truckstop_name="Cheapest B",
                city="City B",
                state="ST",
                retail_price=Decimal("2.50"),
                latitude=0.0,
                longitude=0.0,
                distance_from_start=300.0,
            ),
            StationOnRoute(
                station_id=3,
                truckstop_name="Medium C",
                city="City C",
                state="ST",
                retail_price=Decimal("3.50"),
                latitude=0.0,
                longitude=0.0,
                distance_from_start=400.0,
            ),
        ]
        stops, cost = optimizer.optimize(stations, total_distance_miles=700.0)
        assert len(stops) == 1
        assert stops[0].name == "Cheapest B"
        assert pytest.approx(stops[0].gallons_bought) == 20.0
        assert cost == 50.00

    def test_fills_tank_when_all_ahead_are_expensive(self, optimizer: FuelOptimizer) -> None:
        \"\"\"
        Station A at mile 100 ($2.00), station B at mile 400 ($4.50).
        No cheaper station exists from A. Destination at mile 900.
        Expects: fills full tank at A, buys more at B.
        \"\"\"
        stations: list[StationOnRoute] = [
            StationOnRoute(
                station_id=1,
                truckstop_name="Station A",
                city="City A",
                state="ST",
                retail_price=Decimal("2.00"),
                latitude=0.0,
                longitude=0.0,
                distance_from_start=100.0,
            ),
            StationOnRoute(
                station_id=2,
                truckstop_name="Station B",
                city="City B",
                state="ST",
                retail_price=Decimal("4.50"),
                latitude=0.0,
                longitude=0.0,
                distance_from_start=400.0,
            ),
        ]
        stops, cost = optimizer.optimize(stations, total_distance_miles=900.0)
        assert len(stops) == 2
        assert stops[0].name == "Station A"
        assert pytest.approx(stops[0].gallons_bought) == 10.0
        assert stops[1].name == "Station B"
        assert pytest.approx(stops[1].gallons_bought) == 30.0
        assert cost == 155.00

    def test_multiple_stops_long_route(self, optimizer: FuelOptimizer, sample_stations: list[StationOnRoute]) -> None:
        \"\"\"
        Simulated 900-mile route with 5 sample stations.
        \"\"\"
        stops, cost = optimizer.optimize(sample_stations, total_distance_miles=900.0)
        assert len(stops) == 1
        assert stops[0].name == "Cheap Stop C"
        assert pytest.approx(stops[0].gallons_bought) == 40.0
        assert cost == 104.00

    def test_impossible_route_raises_error(self, optimizer: FuelOptimizer) -> None:
        \"\"\"Station gap > 500 miles with no intermediate stations. Expects OptimizationError.\"\"\"
        stations: list[StationOnRoute] = [
            StationOnRoute(
                station_id=1,
                truckstop_name="Station A",
                city="City A",
                state="ST",
                retail_price=Decimal("3.00"),
                latitude=0.0,
                longitude=0.0,
                distance_from_start=600.0,
            )
        ]
        with pytest.raises(OptimizationError):
            optimizer.optimize(stations, total_distance_miles=900.0)

    def test_cost_rounding(self, optimizer: FuelOptimizer) -> None:
        \"\"\"Verifies total_fuel_cost is rounded to 2 decimal places.\"\"\"
        stations: list[StationOnRoute] = [
            StationOnRoute(
                station_id=1,
                truckstop_name="Station A",
                city="City A",
                state="ST",
                retail_price=Decimal("3.14159"),
                latitude=0.0,
                longitude=0.0,
                distance_from_start=300.0,
            )
        ]
        stops, cost = optimizer.optimize(stations, total_distance_miles=600.0)
        assert cost == 31.42


class TestFuelOptimizerProjection:
    def test_project_stations_onto_route_correct_ordering(self, optimizer: FuelOptimizer) -> None:
        \"\"\"Gives a synthetic route polyline and station lat/lons, asserts sorted distance_from_start.\"\"\"
        route_coords = [
            (-90.0, 30.0),
            (-90.0, 31.0),
            (-90.0, 32.0),
        ]
        stations = [
            StationOnRoute(
                station_id=1,
                truckstop_name="Far Ahead",
                city="City A",
                state="ST",
                retail_price=Decimal("3.00"),
                latitude=31.8,
                longitude=-90.0,
            ),
            StationOnRoute(
                station_id=2,
                truckstop_name="Middle",
                city="City B",
                state="ST",
                retail_price=Decimal("3.00"),
                latitude=30.5,
                longitude=-90.0,
            ),
        ]
        projected = optimizer.project_stations_onto_route(route_coords, stations)
        assert len(projected) == 2
        assert projected[0].truckstop_name == "Middle"
        assert projected[1].truckstop_name == "Far Ahead"
        assert projected[0].distance_from_start < projected[1].distance_from_start

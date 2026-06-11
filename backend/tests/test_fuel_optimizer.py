"""
Unit tests for FuelOptimizer service.

All tests use plain Python dataclasses (StationOnRoute) — no DB required.

Test cases:
    TestFuelOptimizerBasic
        test_direct_route_no_stop_needed
            Route = 400 miles, full tank (500 mile range).
            Expects: no fuel stops, total_cost = 0.

        test_single_stop_required
            Route = 600 miles, one station at mile 300, price $3.00.
            Expects: one stop, gallons_bought = (600-500)/10 = 10,
            cost = $30.00.

        test_chooses_cheapest_station_within_range
            Three stations at miles 200, 300, 400 with prices $4.00, $2.50, $3.50.
            Start at mile 0, destination at mile 700.
            Expects: optimizer buys at $2.50 station (cheapest within reach).

        test_fills_tank_when_all_ahead_are_expensive
            Station A at mile 100 ($2.00), station B at mile 400 ($4.50).
            No cheaper station exists from A. Destination at mile 900.
            Expects: fills full tank at A, buys more at B.

        test_multiple_stops_long_route
            Simulated 1500-mile route with 8 stations at varying prices.
            Expects: at least 2 stops, total cost within expected bounds.

        test_impossible_route_raises_error
            Station gap > 500 miles with no intermediate stations.
            Expects: OptimizationError raised.

        test_cost_rounding
            Verifies total_fuel_cost is rounded to 2 decimal places.

    TestFuelOptimizerProjection
        test_project_stations_onto_route_correct_ordering
            Gives a synthetic route polyline and 3 station lat/lons.
            Asserts returned distances are sorted and approximately correct.
"""

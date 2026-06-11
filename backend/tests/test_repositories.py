"""
Tests for the FuelStationRepository PostGIS spatial queries.

Test cases:
    TestFuelStationRepository
        test_find_stations_near_route_returns_nearby_only
            Creates 3 stations: 2 within 5 miles of a route linestring, 1 far away.
            Calls find_stations_near_route().
            Asserts only the 2 nearby stations are returned.

        test_stations_ordered_by_price
            Creates 3 stations all within the buffer.
            Asserts returned list is sorted by retail_price ascending.

        test_empty_result_when_no_stations_in_corridor
            Route in Nevada desert with no stations in DB nearby.
            Asserts empty list returned (not an error).

        test_count_returns_total_station_count
            Creates 10 stations.
            Asserts count() == 10.
"""

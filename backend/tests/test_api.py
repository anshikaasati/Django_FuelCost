"""
Integration tests for the route optimization API endpoint.

Uses Django's test database + DRF APIClient.
ORS API calls are mocked. Redis is replaced with locmem cache.

Test cases:
    TestRouteOptimizeEndpoint
        test_successful_optimize_response
            POST {"start": "Dallas, TX", "finish": "Chicago, IL"}
            Asserts:
                - HTTP 200
                - response contains distance_miles, duration_hours, total_fuel_cost
                - fuel_stops is a list
                - route_geojson is a valid GeoJSON FeatureCollection
                - total_fuel_cost > 0

        test_missing_start_field
            POST {"finish": "Chicago, IL"}
            Asserts HTTP 400, error field present.

        test_blank_start_field
            POST {"start": "", "finish": "Chicago, IL"}
            Asserts HTTP 400.

        test_start_equals_finish
            POST {"start": "Dallas, TX", "finish": "dallas, tx"}
            Asserts HTTP 400.

        test_cache_hit_returns_same_result
            Two identical POSTs in sequence.
            Asserts second response is served from cache (ORS mock called once).

        test_ors_unavailable_returns_503
            ORS mock raises RoutingAPIError.
            Asserts HTTP 503.

        test_ungeocodable_location_returns_422
            "start": "XYZZY NOWHERE LAND 99999"
            Asserts HTTP 422.

    TestHealthCheckEndpoint
        test_health_ok
            GET /health/ when DB and Redis are healthy.
            Asserts HTTP 200, {"status": "ok"}.

        test_health_degraded_on_db_error
            Patches DB to raise OperationalError.
            Asserts HTTP 503, {"status": "degraded", "database": "error"}.
"""

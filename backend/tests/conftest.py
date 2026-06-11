"""
Pytest fixtures shared across all test modules.

Fixtures defined here (scope noted):
    db_fuel_stations (function)
        Creates a set of mock FuelStation objects in the test DB.
        Returns list[FuelStation].

    mock_ors_client (function)
        Returns a MagicMock of ORSClient with a preset RouteResult:
            distance_m = 1_557_230 (967.3 miles)
            duration_s = 54_720   (15.2 hours)
            geometry   = [(lon, lat), ...]  — synthetic corridor

    mock_redis_cache (function)
        Patches django.core.cache with a locmem cache for test isolation.

    api_client (function)
        DRF APIClient instance, unauthenticated.

    sample_route_request (function)
        Returns dict: {"start": "Dallas, TX", "finish": "Chicago, IL"}
"""

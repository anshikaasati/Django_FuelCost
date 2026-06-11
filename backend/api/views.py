"""
DRF Views for the Route Optimization API.

All views follow the thin-controller pattern:
  Validate input → delegate to service → serialize output → return Response.
No business logic lives in views.

=============================================================================
RouteOptimizeView (APIView)
=============================================================================
Endpoint:  POST /api/v1/routes/optimize/
Auth:      AllowAny (public endpoint; no auth required for this assessment)
Throttle:  AnonRateThrottle — 60 requests/hour per IP (configurable)

Request Body (application/json):
    { "start": "Dallas, TX", "finish": "Chicago, IL" }

Success Response 200:
    {
      "distance_miles":   967.3,
      "duration_hours":   15.2,
      "total_fuel_cost":  294.55,
      "fuel_stops":       [ ... ],
      "route_geojson":    { ... GeoJSON FeatureCollection ... }
    }

Error Responses:
    400  — Invalid or missing start/finish (validation error)
    422  — Start/finish location could not be geocoded
    503  — OpenRouteService API unavailable
    500  — Unexpected server error (logged with request ID)

Flow:
    1. Deserialize + validate request via RouteOptimizeRequestSerializer
    2. Check RouteRepository cache → return cached result if hit
    3. Geocode start/finish via RouteService._geocode_location() (Redis-cached)
    4. Fetch route from ORSClient (Redis-cached)
    5. Query FuelStationRepository.find_stations_near_route()
    6. Run FuelOptimizer.optimize()
    7. Cache result via RouteRepository.cache_result()
    8. Serialize + return response

Structured log fields emitted per request:
    request_id, start, finish, cache_hit, duration_ms, stations_evaluated, stops_selected

=============================================================================
HealthCheckView (APIView)
=============================================================================
Endpoint:  GET /health/
Auth:      AllowAny

Response 200:
    {
      "status":    "ok",
      "database":  "ok" | "error",
      "cache":     "ok" | "error",
      "stations":  6738           // total FuelStation count
    }

Response 503 (if any dependency is down):
    { "status": "degraded", "database": "error", "cache": "ok", ... }

Checks performed:
    - database: SELECT 1 via Django connection
    - cache: Redis PING via django.core.cache
    - stations: FuelStationRepository.count()
"""

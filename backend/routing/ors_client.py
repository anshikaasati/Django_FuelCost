"""
OpenRouteService (ORS) client.

Class: ORSClient
----------------
Thin wrapper around the ORS Directions API (v2).

Constructor:
    api_key (str)   — loaded from settings.ORS_API_KEY
    base_url (str)  — default: "https://api.openrouteservice.org"

Methods:
    get_route(start_coords, end_coords) -> RouteResult
        Calls POST /v2/directions/driving-car with a GeoJSON LineString body.
        Returns a RouteResult dataclass containing:
            geometry     (list[tuple[float, float]])  — decoded coordinate list
            distance_m   (float)                      — route distance in metres
            duration_s   (float)                      — route duration in seconds

        Cache strategy:
            - Cache key: sha256(f"{start_coords}:{end_coords}")
            - Backend: Django's default cache (Redis)
            - TTL: 24 hours (routes between the same points are stable)
            - On cache hit: deserializes RouteResult from JSON, skips HTTP call
            - On cache miss: calls ORS, caches serialized result, returns data

        Error handling:
            - Raises RoutingAPIError on HTTP 4xx/5xx
            - Raises RoutingAPITimeoutError on connection/read timeout

Dataclasses:
    RouteResult:
        geometry     list[tuple[float, float]]  — (lon, lat) coordinate pairs
        distance_m   float
        duration_s   float

Exceptions (defined here, imported by callers):
    RoutingAPIError(Exception)
    RoutingAPITimeoutError(RoutingAPIError)
"""

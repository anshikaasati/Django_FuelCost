"""
Route orchestration service.

Class: RouteService
-------------------
High-level orchestrator that coordinates:
  1. Geocoding the start/finish strings → (lat, lon)
  2. Calling ORSClient to fetch route geometry and distance/duration
  3. Calling FuelStationRepository to find stations within route corridor
  4. Calling FuelOptimizer.optimize() to select optimal fuel stops
  5. Assembling the final API response payload

Called by: api.views.RouteOptimizeView (the only consumer)

Methods:
    optimize_route(start_str, finish_str) -> RouteOptimizationResult

    _geocode_location(location_str) -> tuple[float, float]
        Calls Nominatim for start/finish user input.
        Unlike station geocoding, this CAN be called during API requests —
        but results are cached in Redis (TTL: 1 hour) to minimise latency.
        Uses a different Nominatim query strategy: sends the full free-text
        string and picks the first USA result.

RouteOptimizationResult (dataclass):
    distance_miles   float
    duration_hours   float
    total_fuel_cost  float
    fuel_stops       list[FuelStop]
    route_geojson    dict          — GeoJSON LineString FeatureCollection
"""

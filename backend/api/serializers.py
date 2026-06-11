"""
DRF Serializers for the Route Optimization API.

RouteOptimizeRequestSerializer
-------------------------------
Input serializer for POST /api/v1/routes/optimize/

Fields:
    start   CharField(required=True, max_length=500)
            Free-text start location, e.g. "Dallas, TX" or "Chicago IL".
    finish  CharField(required=True, max_length=500)
            Free-text finish location.

Validation:
    validate_start / validate_finish:
        - Strips leading/trailing whitespace
        - Raises ValidationError if blank after stripping
        - Raises ValidationError if value is suspiciously long (>500 chars)
    validate (cross-field):
        - Raises ValidationError if start.lower() == finish.lower()

----------------------------------------------------------------------

FuelStopSerializer
-------------------
Serializes a single FuelStop for output.

Fields:
    name                    CharField   — station name
    city                    CharField
    state                   CharField
    price                   DecimalField(decimal_places=2)
    distance_from_start     FloatField  — miles from start of route
    gallons_bought          FloatField
    segment_cost            FloatField  — cost at this stop (2dp)

----------------------------------------------------------------------

RouteOptimizeResponseSerializer
---------------------------------
Output serializer for the successful optimize response.

Fields:
    distance_miles      FloatField
    duration_hours      FloatField
    total_fuel_cost     FloatField
    fuel_stops          FuelStopSerializer(many=True)
    route_geojson       DictField   — GeoJSON FeatureCollection

----------------------------------------------------------------------

ErrorSerializer
---------------
Standard error envelope for API error responses.

Fields:
    error   CharField    — short machine-readable error code
    detail  CharField    — human-readable message
    field   CharField    — optional; which request field caused the error
"""

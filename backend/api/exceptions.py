"""
Custom DRF exception handler.

Maps domain exceptions to appropriate HTTP response codes:

    RoutingAPIError          → 503 Service Unavailable
    RoutingAPITimeoutError   → 504 Gateway Timeout
    GeocodingError           → 422 Unprocessable Entity
    ValidationError          → 400 Bad Request (default DRF behaviour)
    Exception                → 500 Internal Server Error (logged with traceback)

All error responses use the ErrorSerializer envelope format:
    { "error": "<code>", "detail": "<message>" }

Registered in settings.py:
    REST_FRAMEWORK = {
        "EXCEPTION_HANDLER": "api.exceptions.custom_exception_handler"
    }
"""

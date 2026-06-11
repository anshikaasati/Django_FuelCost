"""
Custom DRF exception handler.

Maps domain exceptions to appropriate HTTP status codes and a consistent
error envelope: {"error": "<code>", "detail": "<message>"}.
"""
from __future__ import annotations

import logging

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_default_handler

logger = logging.getLogger("api")


def custom_exception_handler(exc: Exception, context: dict) -> Response | None:
    """
    Route domain exceptions to proper HTTP responses.

    Falls through to DRF's default handler for validation errors (400)
    and auth errors (401/403).
    """
    # Import here to avoid circular imports
    from routing.ors_client import RoutingAPIError, RoutingAPITimeoutError
    from services.fuel_optimizer import OptimizationError
    from services.route_service import LocationGeocodingError

    # Domain → HTTP mapping
    if isinstance(exc, RoutingAPITimeoutError):
        logger.error("ors_timeout", extra={"error": str(exc)})
        return _error_response("routing_timeout", str(exc), status.HTTP_504_GATEWAY_TIMEOUT)

    if isinstance(exc, RoutingAPIError):
        logger.error("ors_error", extra={"error": str(exc), "status": exc.status_code})
        return _error_response(
            "routing_unavailable",
            "The routing service is temporarily unavailable. Please try again.",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    if isinstance(exc, LocationGeocodingError):
        logger.warning("geocoding_error", extra={"error": str(exc)})
        return _error_response(
            "location_not_found",
            str(exc),
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    if isinstance(exc, OptimizationError):
        logger.warning("optimization_error", extra={"error": str(exc)})
        return _error_response(
            "route_impossible",
            str(exc),
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    # Fall back to DRF default (handles ValidationError → 400 etc.)
    response = drf_default_handler(exc, context)
    if response is not None:
        # Reformat DRF default error into our envelope
        errors = response.data
        if isinstance(errors, dict):
            first_field = next(iter(errors), None)
            first_msg = errors[first_field] if first_field else str(errors)
            if isinstance(first_msg, list):
                first_msg = first_msg[0]
            response.data = {
                "error": "validation_error",
                "detail": str(first_msg),
                "field": first_field,
            }
        return response

    # Unexpected server error — log with traceback
    logger.exception("unhandled_exception", exc_info=exc)
    return _error_response(
        "internal_error",
        "An unexpected error occurred. Our team has been notified.",
        status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


def _error_response(code: str, detail: str, http_status: int) -> Response:
    return Response(
        {"error": code, "detail": detail},
        status=http_status,
    )

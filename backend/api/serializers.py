"""
DRF serializers for the Route Optimization API.

Input validation is strict and returns descriptive errors.
Output serialization is read-only (no write back to DB).
"""
from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers


# ────────────────────────────────────────────────────────────────────────────
# Request
# ────────────────────────────────────────────────────────────────────────────


class RouteOptimizeRequestSerializer(serializers.Serializer):
    """Validates POST /api/v1/routes/optimize/ input."""

    start = serializers.CharField(
        max_length=500,
        help_text='Start location, e.g. "Dallas, TX" or "1600 Pennsylvania Ave, Washington DC"',
    )
    finish = serializers.CharField(
        max_length=500,
        help_text='Finish location, e.g. "Chicago, IL"',
    )

    def validate_start(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Start location cannot be blank.")
        return value

    def validate_finish(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Finish location cannot be blank.")
        return value

    def validate(self, attrs: dict) -> dict:
        if attrs["start"].lower() == attrs["finish"].lower():
            raise serializers.ValidationError(
                {"finish": "Start and finish locations must be different."}
            )
        return attrs


# ────────────────────────────────────────────────────────────────────────────
# Response
# ────────────────────────────────────────────────────────────────────────────


class FuelStopSerializer(serializers.Serializer):
    """Serializes a single optimized fuel stop."""

    name = serializers.CharField()
    city = serializers.CharField()
    state = serializers.CharField()
    price = serializers.DecimalField(max_digits=10, decimal_places=2)
    distance_from_start = serializers.FloatField()
    gallons_bought = serializers.FloatField()
    segment_cost = serializers.FloatField()


class RouteOptimizeResponseSerializer(serializers.Serializer):
    """Serializes the full route optimization response."""

    distance_miles = serializers.FloatField()
    duration_hours = serializers.FloatField()
    total_fuel_cost = serializers.FloatField()
    fuel_stops = FuelStopSerializer(many=True)
    route_geojson = serializers.DictField()


# ────────────────────────────────────────────────────────────────────────────
# Error envelope
# ────────────────────────────────────────────────────────────────────────────


class ErrorSerializer(serializers.Serializer):
    """Standard error envelope for all API error responses."""

    error = serializers.CharField(help_text="Machine-readable error code.")
    detail = serializers.CharField(help_text="Human-readable error description.")
    field = serializers.CharField(
        required=False,
        allow_null=True,
        help_text="Request field that caused the error, if applicable.",
    )

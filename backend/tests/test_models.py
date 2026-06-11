"""
Unit tests for the FuelStation model.

Tests database-level behaviour: geometry derivation, constraints, precision.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.gis.geos import Point
from django.db import IntegrityError

from fuel.models import FuelStation


@pytest.mark.django_db
class TestFuelStationModel:
    def _make(self, **kwargs) -> FuelStation:
        defaults = {
            "id": 9999,
            "truckstop_name": "Test Station",
            "address": "I-44, EXIT 283",
            "city": "Big Cabin",
            "state": "OK",
            "retail_price": Decimal("3.259"),
            "latitude": 36.537,
            "longitude": -95.011,
        }
        defaults.update(kwargs)
        station = FuelStation(**defaults)
        station.save()
        return station

    def test_geom_populated_on_save(self) -> None:
        """save() must build a Point(lon, lat) from lat/lon fields."""
        station = self._make()
        assert station.geom is not None
        assert isinstance(station.geom, Point)
        assert station.geom.srid == 4326
        assert station.geom.x == pytest.approx(-95.011, abs=1e-5)
        assert station.geom.y == pytest.approx(36.537, abs=1e-5)

    def test_geom_updated_when_coordinates_change(self) -> None:
        """Changing lat/lon then saving must update geom."""
        station = self._make()
        station.latitude = 40.0
        station.longitude = -90.0
        station.save()

        refreshed = FuelStation.objects.get(pk=station.pk)
        assert refreshed.geom.y == pytest.approx(40.0, abs=1e-5)
        assert refreshed.geom.x == pytest.approx(-90.0, abs=1e-5)

    def test_str_representation(self) -> None:
        station = self._make()
        assert str(station) == "Test Station (Big Cabin, OK)"

    def test_repr_contains_key_fields(self) -> None:
        station = self._make()
        r = repr(station)
        assert "id=9999" in r
        assert "state=OK" in r

    def test_retail_price_precision(self) -> None:
        """Prices with 4 decimal places must round-trip correctly."""
        station = self._make(retail_price=Decimal("3.0073"))
        refreshed = FuelStation.objects.get(pk=station.pk)
        assert refreshed.retail_price == Decimal("3.0073")

    def test_unique_id_constraint(self) -> None:
        """Two stations with the same OPIS ID must raise IntegrityError."""
        self._make(id=1001)
        with pytest.raises(IntegrityError):
            self._make(id=1001, truckstop_name="Duplicate")

    def test_default_ordering_by_price(self) -> None:
        """Default queryset ordering should be cheapest first."""
        self._make(id=101, retail_price=Decimal("4.00"))
        self._make(id=102, retail_price=Decimal("2.50"))
        self._make(id=103, retail_price=Decimal("3.25"))

        prices = list(FuelStation.objects.values_list("retail_price", flat=True))
        assert prices == sorted(prices)

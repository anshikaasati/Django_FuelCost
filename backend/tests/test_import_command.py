\"\"\"
Tests for the import_fuel_prices management command.
\"\"\"
from __future__ import annotations

import csv
from decimal import Decimal
from typing import Generator
from unittest.mock import MagicMock, patch
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from fuel.models import FuelStation


@pytest.mark.django_db
class TestImportFuelPricesCommand:
    @pytest.fixture
    def csv_file(self, tmp_path) -> str:
        \"\"\"Create a temporary CSV file with test data.\"\"\"
        filepath = tmp_path / "test_fuel_prices.csv"
        rows = [
            ["OPIS Truckstop ID", "Truckstop Name", "Address", "City", "State", "Retail Price"],
            ["1001", "PILOT #1001", "123 Exit Rd", "Dallas", "TX", "3.250"],
            ["1002", "LOVES TRAVEL STN", "456 Interstate Hwy", "Chicago", "IL", "3.450"],
            ["1003", "TA TRAVELCENTER", "789 exit 12", "Gary", "IN", "3.100"],
            # Duplicate ID to test deduplication
            ["1001", "PILOT TRAVEL CENTER #1001", "123 Exit Rd", "Dallas", "TX", "3.350"],
            # Row with invalid price
            ["1004", "INVALID STATION", "999 Exit", "Houston", "TX", "abc"],
            # Row with missing city
            ["1005", "MISSING CITY", "888 Rd", "", "TX", "3.000"],
        ]
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerows(rows)
        return str(filepath)

    @pytest.fixture
    def mock_geocoder(self) -> Generator[MagicMock, None, None]:
        \"\"\"Mock the GeocodingService geocode method.\"\"\"
        with patch("fuel.management.commands.import_fuel_prices.GeocodingService") as mock_class:
            mock_instance = mock_class.return_value
            mock_instance.geocode.side_effect = lambda city, state: {
                ("Dallas", "TX"): ((32.7767, -96.7970), True),
                ("Chicago", "IL"): ((41.8781, -87.6298), False),
                ("Gary", "IN"): ((41.5934, -87.3464), True),
            }.get((city, state), (None, False))
            yield mock_instance

    def test_imports_all_valid_stations_with_deduplication(self, csv_file, mock_geocoder) -> None:
        \"\"\"
        Runs the command.
        1001 (Pilot) is deduplicated (longer name PILOT TRAVEL CENTER #1001, avg price 3.30).
        1002 (Loves) is imported.
        1003 (TA) is imported.
        Expected: 3 stations in database.
        \"\"\"
        call_command("import_fuel_prices", csv_path=csv_file)

        assert FuelStation.objects.count() == 3

        # Check deduplicated station (1001)
        st1001 = FuelStation.objects.get(pk=1001)
        assert st1001.truckstop_name == "PILOT TRAVEL CENTER #1001"
        assert st1001.retail_price == Decimal("3.30")
        assert st1001.city == "Dallas"
        assert st1001.latitude == pytest.approx(32.7767)

        # Check other stations
        st1002 = FuelStation.objects.get(pk=1002)
        assert st1002.truckstop_name == "LOVES TRAVEL STN"
        assert st1002.retail_price == Decimal("3.45")

        # Geocoding service was called for Chicago (not cached)
        assert mock_geocoder.geocode.call_count == 3

    def test_dry_run_does_not_write_to_db(self, csv_file, mock_geocoder) -> None:
        \"\"\"Runs with --dry-run flag. FuelStation.objects.count() == 0.\"\"\"
        call_command("import_fuel_prices", csv_path=csv_file, dry_run=True)
        assert FuelStation.objects.count() == 0

    def test_clear_flag_removes_existing_records(self, csv_file, mock_geocoder) -> None:
        \"\"\"Pre-populate a station, then import with --clear. Populated should be gone.\"\"\"
        FuelStation.objects.create(
            id=9999,
            truckstop_name="Old Station",
            address="Old Rd",
            city="Old City",
            state="TX",
            retail_price=Decimal("3.00"),
            latitude=32.0,
            longitude=-97.0,
            geom="POINT(-97.0 32.0)"
        )
        assert FuelStation.objects.count() == 1

        call_command("import_fuel_prices", csv_path=csv_file, clear=True)

        assert FuelStation.objects.count() == 3
        with pytest.raises(FuelStation.DoesNotExist):
            FuelStation.objects.get(pk=9999)

    def test_missing_csv_file_raises_error(self) -> None:
        \"\"\"Exiting command on non-existent CSV path raises CommandError.\"\"\"
        with pytest.raises(CommandError):
            call_command("import_fuel_prices", csv_path="non_existent_file.csv")

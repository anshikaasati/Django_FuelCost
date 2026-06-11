"""
Management command: import_fuel_prices

Imports fuel station data from the OPIS CSV into the FuelStation table.

Algorithm
---------
1. Parse & validate every CSV row.
2. Group rows by OPIS Truckstop ID to deduplicate.
3. For each unique ID:
   a. Canonical name  → longest name string across all rows for that ID.
   b. Canonical price → mean retail_price across all rows.
4. Geocode each unique (city, state) pair using the local cache first,
   falling back to Nominatim with rate-limit compliance.
5. Bulk-insert via FuelStation.objects.bulk_create(..., ignore_conflicts=True).

Usage
-----
    python manage.py import_fuel_prices
    python manage.py import_fuel_prices --csv-path /path/to/file.csv
    python manage.py import_fuel_prices --batch-size 1000
    python manage.py import_fuel_prices --dry-run
    python manage.py import_fuel_prices --clear
"""

from __future__ import annotations

import csv
import logging
import time
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from django.conf import settings
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError

from fuel.models import FuelStation
from routing.geocoding import GeocodingService

logger = logging.getLogger("fuel")

# Reasonable retail price bounds in USD/gallon for US diesel
MIN_PRICE = Decimal("0.50")
MAX_PRICE = Decimal("15.00")

# Valid US state abbreviations
VALID_STATES: frozenset[str] = frozenset(
    [
        "AL",
        "AK",
        "AZ",
        "AR",
        "CA",
        "CO",
        "CT",
        "DE",
        "FL",
        "GA",
        "HI",
        "ID",
        "IL",
        "IN",
        "IA",
        "KS",
        "KY",
        "LA",
        "ME",
        "MD",
        "MA",
        "MI",
        "MN",
        "MS",
        "MO",
        "MT",
        "NE",
        "NV",
        "NH",
        "NJ",
        "NM",
        "NY",
        "NC",
        "ND",
        "OH",
        "OK",
        "OR",
        "PA",
        "RI",
        "SC",
        "SD",
        "TN",
        "TX",
        "UT",
        "VT",
        "VA",
        "WA",
        "WV",
        "WI",
        "WY",
        "DC",
    ]
)


class Command(BaseCommand):
    help = (
        "Import fuel station prices from CSV into the FuelStation table. "
        "Geocodes unique (city, state) pairs using a local cache, then Nominatim."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--csv-path",
            type=str,
            default=settings.FUEL_CSV_PATH,
            help="Path to the fuel prices CSV file.",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=500,
            help="Number of records per bulk_create batch (default: 500).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            help="Parse and geocode but do NOT write to the database.",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            default=False,
            help="Truncate FuelStation table before importing. USE WITH CARE.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        csv_path = Path(options["csv_path"])
        if not csv_path.exists():
            raise CommandError(f"CSV file not found: {csv_path}")

        batch_size: int = options["batch_size"]
        dry_run: bool = options["dry_run"]

        if options["clear"] and not dry_run:
            count = FuelStation.objects.all().delete()[0]
            self.stdout.write(self.style.WARNING(f"Cleared {count} existing records."))

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN — no database writes."))

        # ── Step 1: Parse CSV ────────────────────────────────────────────────
        t0 = time.monotonic()
        raw_rows, parse_errors = self._parse_csv(csv_path)
        self.stdout.write(
            f"Parsed {len(raw_rows):,} valid rows "
            f"({parse_errors} skipped) in {time.monotonic() - t0:.2f}s"
        )

        # ── Step 2 & 3: Deduplicate ──────────────────────────────────────────
        canonical = self._deduplicate(raw_rows)
        self.stdout.write(f"Deduplicated to {len(canonical):,} unique stations.")

        # ── Step 4: Geocode ──────────────────────────────────────────────────
        geocoder = GeocodingService(cache_path=settings.GEOCODING_CACHE_FILE)
        coords_map = self._geocode_all(canonical, geocoder)

        # ── Step 5: Build ORM objects ────────────────────────────────────────
        stations: list[FuelStation] = []
        geo_failures = 0

        for station_id, data in canonical.items():
            city_state_key = f"{data['city']}, {data['state']}"
            coords = coords_map.get(city_state_key)
            if coords is None:
                geo_failures += 1
                logger.warning(
                    "geocoding_failed",
                    extra={"city": data["city"], "state": data["state"]},
                )
                continue

            lat, lon = coords
            stations.append(
                FuelStation(
                    id=station_id,
                    truckstop_name=data["truckstop_name"],
                    address=data["address"],
                    city=data["city"],
                    state=data["state"],
                    retail_price=data["retail_price"],
                    latitude=lat,
                    longitude=lon,
                    geom=Point(lon, lat, srid=4326),
                )
            )

        self.stdout.write(
            f"Built {len(stations):,} station objects "
            f"({geo_failures} skipped — geocoding failure)."
        )

        # ── Step 5: Bulk insert ──────────────────────────────────────────────
        if dry_run:
            self.stdout.write(self.style.WARNING("Dry run complete — no DB write."))
            return

        t1 = time.monotonic()
        inserted = 0
        for i in range(0, len(stations), batch_size):
            batch = stations[i : i + batch_size]
            result = FuelStation.objects.bulk_create(batch, ignore_conflicts=True)
            inserted += len(result)

        elapsed = time.monotonic() - t1
        self.stdout.write(
            self.style.SUCCESS(
                f"✓ Import complete: {inserted:,} inserted, "
                f"{len(stations) - inserted:,} skipped (conflicts). "
                f"Bulk insert took {elapsed:.2f}s."
            )
        )

    # ────────────────────────────────────────────────────────────────────────
    # Private helpers
    # ────────────────────────────────────────────────────────────────────────

    def _parse_csv(self, csv_path: Path) -> tuple[list[dict[str, Any]], int]:
        """Parse the CSV and return (valid_rows, error_count)."""
        valid_rows: list[dict[str, Any]] = []
        error_count = 0

        with csv_path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for line_no, row in enumerate(reader, start=2):  # 1-indexed, header=1
                parsed = self._validate_row(row, line_no)
                if parsed is None:
                    error_count += 1
                else:
                    valid_rows.append(parsed)

        return valid_rows, error_count

    def _validate_row(self, row: dict[str, str], line_no: int) -> dict[str, Any] | None:
        """Validate and normalise a single CSV row. Returns None on failure."""
        try:
            station_id = int(row["OPIS Truckstop ID"].strip())
        except (ValueError, KeyError):
            logger.debug("skip_invalid_id", extra={"line": line_no})
            return None

        name = row.get("Truckstop Name", "").strip()
        if not name:
            logger.debug("skip_missing_name", extra={"line": line_no, "id": station_id})
            return None

        address = row.get("Address", "").strip()
        city = row.get("City", "").strip()
        state = row.get("State", "").strip().upper()

        if not city or not state:
            logger.debug("skip_missing_location", extra={"line": line_no})
            return None

        if state not in VALID_STATES:
            logger.debug("skip_invalid_state", extra={"state": state, "line": line_no})
            return None

        try:
            price = Decimal(row["Retail Price"].strip())
        except (InvalidOperation, KeyError):
            logger.debug("skip_invalid_price", extra={"line": line_no})
            return None

        if not (MIN_PRICE <= price <= MAX_PRICE):
            logger.debug(
                "skip_price_out_of_range",
                extra={"price": str(price), "line": line_no},
            )
            return None

        return {
            "id": station_id,
            "truckstop_name": name,
            "address": address,
            "city": city,
            "state": state,
            "retail_price": price,
        }

    def _deduplicate(self, rows: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
        """
        Group rows by OPIS ID and collapse to one canonical record per station.

        Canonical rules:
          - truckstop_name: the longest name variant (most descriptive)
          - retail_price:   average across all price rows for this ID
          - address / city / state: from the row with the longest name
        """
        grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            grouped[row["id"]].append(row)

        canonical: dict[int, dict[str, Any]] = {}
        for station_id, station_rows in grouped.items():
            # Pick the row with the longest name as the canonical metadata source
            best_row = max(station_rows, key=lambda r: len(r["truckstop_name"]))
            avg_price = sum(r["retail_price"] for r in station_rows) / len(station_rows)
            canonical[station_id] = {
                "truckstop_name": best_row["truckstop_name"],
                "address": best_row["address"],
                "city": best_row["city"],
                "state": best_row["state"],
                "retail_price": round(Decimal(str(avg_price)), 4),
            }

        return canonical

    def _geocode_all(
        self,
        canonical: dict[int, dict[str, Any]],
        geocoder: GeocodingService,
    ) -> dict[str, tuple[float, float] | None]:
        """
        Geocode every unique (city, state) pair.
        Returns dict keyed by "City, ST" → (lat, lon) or None.
        """
        unique_locations: set[tuple[str, str]] = {
            (data["city"], data["state"]) for data in canonical.values()
        }
        self.stdout.write(f"Geocoding {len(unique_locations):,} unique city/state pairs...")

        coords_map: dict[str, tuple[float, float] | None] = {}
        cache_hits = 0
        api_calls = 0

        for city, state in sorted(unique_locations):
            key = f"{city}, {state}"
            coords, was_cached = geocoder.geocode(city, state)
            coords_map[key] = coords
            if was_cached:
                cache_hits += 1
            else:
                api_calls += 1

        geocoder.save_cache()
        self.stdout.write(f"Geocoding complete: {cache_hits} cache hits, {api_calls} API calls.")
        return coords_map

"""
Management command: import_fuel_prices

Usage:
    python manage.py import_fuel_prices [--csv-path PATH] [--batch-size N] [--dry-run]

Responsibilities
----------------
1. CSV Parsing & Validation
   - Opens the fuel-prices CSV (default path configurable via --csv-path or settings).
   - Skips rows missing required fields (id, price, city, state).
   - Validates retail_price is a positive float within a reasonable range (0.50–15.00).
   - Trims whitespace from all string fields.

2. Deduplication Strategy
   - Loads all rows into memory grouped by OPIS Truckstop ID.
   - For IDs with multiple rows:
     * Selects the LONGEST truckstop_name string as the canonical name (handles
       "PILOT #1243" vs "PILOT TRAVEL CENTER #1243" — picks the latter).
     * Averages retail_price across all rows for that ID (stores the mean price,
       since duplicates represent different price surveys for the same station).
   - Result: one canonical dict per unique OPIS ID.

3. Geocoding
   - Loads geocoding_cache.json from GEOCODING_CACHE_FILE setting.
   - For each unique (city, state) pair:
     * If present in cache → uses cached (lat, lon) immediately.
     * If missing → calls Nominatim API (city, state, USA) with 1-second sleep
       to respect rate limit. Retries up to 3 times with exponential back-off.
       Saves result (or None on failure) to cache and persists cache to disk.
   - Stations with no geocoding result are skipped (logged as warnings).

4. Bulk Insert
   - Constructs FuelStation ORM objects with geom = Point(lon, lat, srid=4326).
   - Uses FuelStation.objects.bulk_create(batch, batch_size=500,
       ignore_conflicts=True) to upsert existing records without re-inserting.
   - Reports total inserted / skipped / failed counts at exit.

Options:
    --csv-path PATH     Path to the CSV file (default: settings.FUEL_CSV_PATH)
    --batch-size N      Bulk insert batch size (default: 500)
    --dry-run           Parse and geocode but do not write to the database
    --clear             Truncate FuelStation table before importing (dangerous!)
"""

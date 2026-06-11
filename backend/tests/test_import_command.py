"""
Tests for the import_fuel_prices management command.

Test cases:
    TestImportFuelPricesCommand
        test_imports_all_stations
            Calls the command with a minimal test CSV containing 5 rows.
            Asserts FuelStation.objects.count() == 5 afterwards.

        test_deduplication_picks_longest_name
            CSV with 2 rows for the same OPIS ID: "PILOT #87" and "PILOT TRAVEL CENTER #87".
            Asserts only one record created with name="PILOT TRAVEL CENTER #87".

        test_skips_row_with_invalid_price
            CSV row with retail_price = "abc".
            Asserts the row is skipped and command exits without error.

        test_skips_row_with_missing_city
            CSV row with blank city field.
            Asserts the row is skipped (cannot geocode without city/state).

        test_geocoding_cache_used
            Provides a geocoding_cache.json with one entry.
            Asserts the geocoding API is NOT called for that city.

        test_geocoding_fallback_stores_to_cache
            Provides a city not in cache. Mocks the geocoding API call.
            Asserts the cache is updated with the new entry after the command runs.

        test_dry_run_does_not_write_to_db
            Runs with --dry-run flag.
            Asserts FuelStation.objects.count() == 0.

        test_bulk_insert_performance
            Imports 1000 rows. Asserts completion time < 5 seconds.
"""

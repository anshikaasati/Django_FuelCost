"""
Geocoding utilities for resolving city/state names to coordinates.

This module is used ONLY during data import (management command).
It is NEVER called during API request handling.

Class: GeocodingService
-----------------------
Wraps the Nominatim (OpenStreetMap) geocoding API with:
  - A local JSON file cache (geocoding_cache.json) for instant lookups
  - Rate-limit compliance: 1-second sleep between uncached API calls
  - Retry logic: up to 3 attempts with exponential back-off (1s, 2s, 4s)
  - Fallback: city + state + "USA" if full street address fails

Methods:
    geocode(city, state) -> tuple[float, float] | None
        Returns (latitude, longitude) or None if all retries fail.

    load_cache() -> dict
        Reads geocoding_cache.json from disk. Returns empty dict if file absent.

    save_cache() -> None
        Persists the in-memory cache dict to disk.

Cache file format (geocoding_cache.json):
    {
      "Big Cabin, OK": {"lat": 36.537, "lon": -95.011},
      ...
    }

Dependency: Only uses stdlib (urllib, json, time). No third-party geocoding lib.
"""

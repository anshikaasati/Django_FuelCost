"""
Nominatim geocoding service.

Used ONLY during the import_fuel_prices management command.
Never called during API request handling.

Design
------
* Reads/writes a local JSON cache file (geocoding_cache.json) so that
  re-running the import command is instant for already-resolved cities.
* Respects Nominatim's 1-request-per-second rate limit via a threading
  lock + sleep. Safe for single-threaded import use.
* Retries up to MAX_RETRIES times with exponential back-off on transient
  errors (network timeout, HTTP 429).
* Returns (coordinates, was_cached) so callers can report cache stats.
"""
from __future__ import annotations

import json
import logging
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

logger = logging.getLogger("routing")

# Nominatim usage policy: ≤1 request/second
_RATE_LIMIT_SECONDS = 1.1
_NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
_USER_AGENT = "FuelRouteOptimizer/1.0 (contact@example.com)"

MAX_RETRIES = 3
CONNECT_TIMEOUT = 8
READ_TIMEOUT = 8


class GeocodingError(Exception):
    """Raised when geocoding completely fails after all retries."""


class GeocodingService:
    """
    Geocodes (city, state) pairs to (latitude, longitude) tuples.

    Parameters
    ----------
    cache_path : str | Path
        Path to the JSON cache file. Created automatically if absent.
    """

    def __init__(self, cache_path: str | Path) -> None:
        self._cache_path = Path(cache_path)
        self._cache: dict[str, tuple[float, float]] = self._load_cache()
        self._lock = threading.Lock()   # guards _last_request_time
        self._last_request_time: float = 0.0

    # ────────────────────────────────────────────────────────────────────────
    # Public API
    # ────────────────────────────────────────────────────────────────────────

    def geocode(
        self, city: str, state: str
    ) -> tuple[tuple[float, float] | None, bool]:
        """
        Return ((lat, lon), was_cached) for the given city/state.

        Returns (None, False) if all retries fail.
        """
        key = f"{city}, {state}"

        if key in self._cache:
            return self._cache[key], True

        coords = self._fetch_with_retry(city, state)
        if coords is not None:
            self._cache[key] = coords

        return coords, False

    def save_cache(self) -> None:
        """Persist the in-memory cache to disk."""
        self._cache_path.parent.mkdir(parents=True, exist_ok=True)
        with self._cache_path.open("w", encoding="utf-8") as fh:
            json.dump(
                {k: list(v) for k, v in self._cache.items()},
                fh,
                indent=2,
            )
        logger.info("geocoding_cache_saved", extra={"entries": len(self._cache)})

    # ────────────────────────────────────────────────────────────────────────
    # Private helpers
    # ────────────────────────────────────────────────────────────────────────

    def _load_cache(self) -> dict[str, tuple[float, float]]:
        """Load cache from disk. Returns empty dict if file is absent."""
        if not self._cache_path.exists():
            logger.info(
                "geocoding_cache_not_found",
                extra={"path": str(self._cache_path)},
            )
            return {}
        try:
            with self._cache_path.open("r", encoding="utf-8") as fh:
                raw: dict[str, list[float]] = json.load(fh)
            cache = {k: (float(v[0]), float(v[1])) for k, v in raw.items()}
            logger.info(
                "geocoding_cache_loaded",
                extra={"entries": len(cache), "path": str(self._cache_path)},
            )
            return cache
        except (json.JSONDecodeError, (KeyError, IndexError, ValueError)) as exc:
            logger.warning("geocoding_cache_corrupt", extra={"error": str(exc)})
            return {}

    def _fetch_with_retry(
        self, city: str, state: str
    ) -> tuple[float, float] | None:
        """
        Call Nominatim with retry logic. Returns (lat, lon) or None.

        Strategy:
          1. Try full query: "{city}, {state}, USA"
          2. On every attempt, enforce the rate limit.
          3. Retry up to MAX_RETRIES times with exponential back-off.
        """
        query = f"{city}, {state}, USA"
        back_off = 1.0

        for attempt in range(1, MAX_RETRIES + 1):
            self._rate_limit()
            try:
                result = self._call_nominatim(query)
                if result is not None:
                    logger.debug(
                        "geocoded",
                        extra={"query": query, "result": result, "attempt": attempt},
                    )
                    return result
                # Nominatim returned empty results — no point retrying
                logger.debug("geocoding_no_results", extra={"query": query})
                return None
            except (urllib.error.URLError, TimeoutError) as exc:
                logger.warning(
                    "geocoding_attempt_failed",
                    extra={"query": query, "attempt": attempt, "error": str(exc)},
                )
                if attempt < MAX_RETRIES:
                    time.sleep(back_off)
                    back_off *= 2

        logger.error("geocoding_all_retries_failed", extra={"query": query})
        return None

    def _call_nominatim(self, query: str) -> tuple[float, float] | None:
        """
        Perform a single HTTP call to Nominatim.
        Returns (lat, lon) or None if no results found.
        Raises urllib.error.URLError on network failures.
        """
        params = urllib.parse.urlencode(
            {
                "q": query,
                "format": "json",
                "limit": 1,
                "countrycodes": "us",
                "addressdetails": 0,
            }
        )
        url = f"{_NOMINATIM_URL}?{params}"
        req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})

        with urllib.request.urlopen(req, timeout=CONNECT_TIMEOUT + READ_TIMEOUT) as resp:
            data: list[dict[str, str]] = json.loads(resp.read().decode("utf-8"))

        if not data:
            return None

        return float(data[0]["lat"]), float(data[0]["lon"])

    def _rate_limit(self) -> None:
        """Block until at least _RATE_LIMIT_SECONDS have passed since last call."""
        with self._lock:
            elapsed = time.monotonic() - self._last_request_time
            if elapsed < _RATE_LIMIT_SECONDS:
                time.sleep(_RATE_LIMIT_SECONDS - elapsed)
            self._last_request_time = time.monotonic()

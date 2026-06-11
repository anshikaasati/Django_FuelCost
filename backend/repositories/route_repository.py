"""
Route Repository.

Handles caching of complete RouteOptimizationResult objects in Redis
so that identical start+finish pairs are served without re-calling ORS
or the optimizer.

Cache key: SHA-256 of normalised "{start}:{finish}" string (lowercased,
whitespace collapsed) — ensures "Dallas TX" and "dallas, tx" hit the same key.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import TYPE_CHECKING

from django.core.cache import cache

if TYPE_CHECKING:
    from services.route_service import RouteOptimizationResult

logger = logging.getLogger("repositories")


class RouteRepository:
    """Redis-backed cache for route optimization results."""

    _KEY_PREFIX = "route:result:"

    def __init__(self, ttl: int | None = None) -> None:
        from django.conf import settings
        self._ttl = ttl if ttl is not None else settings.ROUTE_CACHE_TTL

    # ────────────────────────────────────────────────────────────────────────
    # Public API
    # ────────────────────────────────────────────────────────────────────────

    def get_cached_result(
        self, start_str: str, finish_str: str
    ) -> "RouteOptimizationResult | None":
        """Return a cached result or None on cache miss."""
        from services.route_service import RouteOptimizationResult

        key = self.build_cache_key(start_str, finish_str)
        raw = cache.get(key)
        if raw is None:
            return None

        logger.info(
            "route_cache_hit",
            extra={"start": start_str, "finish": finish_str},
        )
        return RouteOptimizationResult.from_dict(raw)

    def cache_result(
        self,
        start_str: str,
        finish_str: str,
        result: "RouteOptimizationResult",
    ) -> None:
        """Serialize and store the result in Redis."""
        key = self.build_cache_key(start_str, finish_str)
        cache.set(key, result.to_dict(), timeout=self._ttl)
        logger.info(
            "route_cached",
            extra={
                "start": start_str,
                "finish": finish_str,
                "ttl_s": self._ttl,
            },
        )

    def build_cache_key(self, start_str: str, finish_str: str) -> str:
        """Return a deterministic cache key for a start+finish pair."""
        normalised = self._normalise(f"{start_str}:{finish_str}")
        digest = hashlib.sha256(normalised.encode()).hexdigest()
        return f"{self._KEY_PREFIX}{digest}"

    # ────────────────────────────────────────────────────────────────────────
    # Private helpers
    # ────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _normalise(text: str) -> str:
        """Lowercase and collapse all whitespace to a single space."""
        return re.sub(r"\s+", " ", text.lower().strip())

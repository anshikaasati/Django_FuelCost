"""
Route Repository — caching and persistence layer for route results.

Class: RouteRepository
-----------------------
Handles caching of complete route optimization results so that identical
start+finish pairs are served from Redis without re-calling ORS or the
optimizer.

Cache key strategy:
    sha256(f"{normalised_start}:{normalised_finish}".lower().strip())
    where normalised_start/finish have excess whitespace collapsed.

Cache TTL: 6 hours (routes change infrequently within a day).
Cache backend: Django default cache (Redis).

Methods:
    get_cached_result(start_str, finish_str) -> RouteOptimizationResult | None
        Returns deserialized result if cache hit, else None.

    cache_result(start_str, finish_str, result) -> None
        Serializes RouteOptimizationResult to JSON and stores in Redis.

    build_cache_key(start_str, finish_str) -> str
        Returns the deterministic SHA-256 cache key (exposed for testing).

Note: This repository does NOT write to the PostgreSQL database.
Route results are ephemeral and do not require persistence beyond the
Redis TTL. If persistence is required in future, add a RouteLog model here.
"""

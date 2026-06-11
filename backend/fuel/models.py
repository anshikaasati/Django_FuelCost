"""
Database models for fuel station data.

Models
------
FuelStation
    Represents a single fuel retail truckstop location from the OPIS dataset.

    Fields:
        id              (IntegerField, PK) — OPIS Truckstop ID, not auto-generated.
                        Preserves upstream ID to enable idempotent re-imports.
        truckstop_name  (CharField, max_length=255) — Canonical station name.
                        During import, the longest variant is selected when multiple
                        name variants exist for the same OPIS ID.
        address         (CharField, max_length=255) — Street address or highway exit.
        city            (CharField, max_length=100) — City name (trimmed on save).
        state           (CharField, max_length=2)   — 2-letter US state abbreviation.
        retail_price    (DecimalField, max_digits=10, decimal_places=4)
                        Retail diesel price in USD. Supports up to 8 significant digits
                        from the source CSV (prices like 3.00733333).
        latitude        (FloatField) — WGS-84 decimal degrees. Populated by geocoder.
        longitude       (FloatField) — WGS-84 decimal degrees. Populated by geocoder.
        geom            (PointField, srid=4326) — PostGIS geometry column.
                        Derived from latitude/longitude on save().
                        Indexed by a PostgreSQL GIST spatial index for fast
                        ST_DWithin / ST_Intersects queries.
        created_at      (DateTimeField, auto_now_add=True)
        updated_at      (DateTimeField, auto_now=True)

    Meta:
        indexes:
            - GistIndex(fields=['geom'])       — spatial proximity lookups
            - Index(fields=['state'])          — filter by state
            - Index(fields=['retail_price'])   — sort by cheapest price
            - Index(fields=['state', 'retail_price'])  — combined filter+sort

    Manager:
        Default manager + custom GeoManager for spatial QuerySet support.

    Methods:
        save() — Rebuilds `geom` from lat/lon before every save.
        __str__ — Returns "truckstop_name (city, state)"
"""

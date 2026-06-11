"""
Fuel Station Repository — data access layer for FuelStation queries.

This class is the ONLY place in the codebase that imports and queries
the FuelStation ORM model. Views and services receive plain dataclasses
(StationOnRoute), never raw ORM instances.

Class: FuelStationRepository
-----------------------------

Methods:
    find_stations_near_route(route_linestring, buffer_miles) -> list[StationOnRoute]
        -----------------------------------------------------------------------
        PostGIS query strategy:
        1. Accept a Django GEOSGeometry LineString object (SRID 4326)
           representing the full decoded route polyline from ORS.
        2. Convert buffer_miles → metres (1 mile = 1609.344 m).
        3. Execute a single geospatial SQL query:

               SELECT id, truckstop_name, city, state, retail_price,
                      latitude, longitude
               FROM fuel_fuelstation
               WHERE ST_DWithin(
                   geom::geography,
                   ST_GeomFromText(<route_wkt>, 4326)::geography,
                   <buffer_metres>
               )
               ORDER BY retail_price ASC;

           ST_DWithin on geography type performs accurate spheroidal distance
           calculations in metres. The GIST index on `geom` is used to prune
           the search space before the exact distance check.

        4. Returns list[StationOnRoute] dataclass instances.
           Projection of each station's distance_from_start along the route
           is handled by the caller (FuelOptimizer._project_stations_onto_route).

        Performance note:
           For a 1000-mile route with a 5-mile buffer, the corridor intersects
           roughly 400–800 stations from the full dataset of ~6,700. The spatial
           index reduces this to a sub-millisecond lookup.

    get_by_id(station_id) -> StationOnRoute | None
        Simple PK lookup, used in testing and admin utilities.

    count() -> int
        Returns total number of loaded stations. Used by health check endpoint.
"""

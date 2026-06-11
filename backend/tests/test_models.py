"""
Unit tests for FuelStation model.

Test cases:
    TestFuelStationModel
        test_geom_populated_on_save
            Creates a FuelStation with lat/lon, calls save(),
            asserts geom is a Point with the correct SRID and coordinates.

        test_geom_updated_on_lat_lon_change
            Saves a station, updates latitude, saves again,
            asserts geom.y matches the new latitude.

        test_str_representation
            Asserts __str__ returns "Name (City, ST)".

        test_retail_price_precision
            Saves a price of Decimal('3.00733333'),
            retrieves from DB, asserts value matches to 8dp.

        test_unique_id_constraint
            Attempts to insert two FuelStations with the same id,
            asserts IntegrityError is raised.
"""

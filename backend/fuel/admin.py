"""
Django admin configuration for the `fuel` app.

FuelStationAdmin:
    - list_display: id, truckstop_name, city, state, retail_price, latitude, longitude
    - list_filter: state
    - search_fields: truckstop_name, city, address
    - ordering: retail_price
    - readonly_fields: geom, created_at, updated_at
"""

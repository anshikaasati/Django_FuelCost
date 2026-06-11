"""
URL routing for the `api` app.

app_name = 'api'

URL patterns (all under /api/v1/):
    routes/optimize/  → RouteOptimizeView   name='route-optimize'

Included in config.urls as:
    path('api/v1/', include('api.urls', namespace='api'))
"""

"""
Django settings for the Fuel Route Optimization API.

Responsibilities:
- Installed apps: Django, DRF, PostGIS, drf-spectacular, django-redis, corsheaders
- Database: PostgreSQL 16 with PostGIS extension, configured via environment variables
- Caching: Redis, configured via CACHE_URL environment variable
- Logging: Structured JSON logging via python-json-logger
- Security: SECRET_KEY, ALLOWED_HOSTS, CORS, DEBUG — all from environment
- REST Framework: Default authentication, throttling, pagination settings
- Spectacular: OpenAPI schema generation settings

Environment variables consumed (see .env.example):
  DATABASE_URL, REDIS_URL, SECRET_KEY, DEBUG, ALLOWED_HOSTS,
  ORS_API_KEY, ORS_BASE_URL, GEOCODING_CACHE_FILE, CORS_ALLOWED_ORIGINS
"""

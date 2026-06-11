"""
Makefile targets for the project.

Targets:
  make run              → docker compose up --build
  make stop             → docker compose down
  make test             → docker compose exec web pytest --cov=. --cov-report=term-missing
  make import-data      → docker compose exec web python manage.py import_fuel_prices
  make migrate          → docker compose exec web python manage.py migrate
  make shell            → docker compose exec web python manage.py shell
  make lint             → ruff check . && mypy .
  make format           → ruff format .
  make logs             → docker compose logs -f web
"""

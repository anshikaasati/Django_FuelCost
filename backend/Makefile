.PHONY: run stop test import-data migrate shell lint format logs

run:
	docker compose up --build -d

stop:
	docker compose down

test:
	docker compose exec web pytest --cov=. --cov-report=term-missing

import-data:
	docker compose exec web python manage.py import_fuel_prices

migrate:
	docker compose exec web python manage.py migrate

shell:
	docker compose exec web python manage.py shell

lint:
	ruff check .
	mypy .

format:
	ruff format .

logs:
	docker compose logs -f web

#!/bin/sh

# Exit immediately if a command exits with a non-zero status.
set -e

echo "Waiting for database..."
until pg_isready -h db -p 5432 -U fuel_user; do
  echo "Database is unavailable - sleeping"
  sleep 1
done

echo "Database is up - running migrations"
python manage.py migrate --noinput

echo "Starting command: $@"
exec "$@"

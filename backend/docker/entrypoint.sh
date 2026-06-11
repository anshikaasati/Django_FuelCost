"""
Docker entrypoint script.

Executed before gunicorn starts. Performs:
    1. wait_for_postgres()  — loops with pg_isready until DB accepts connections
    2. python manage.py migrate --noinput
    3. Delegates to CMD (gunicorn or runserver)
"""

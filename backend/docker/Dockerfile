"""
Dockerfile for the Django application.

Stages:
    base
        FROM python:3.13-slim-bookworm
        Installs system dependencies:
            - libgdal-dev, libgeos-dev  (required by django.contrib.gis)
            - gcc, build-essential       (for compiling Python extensions)
        Sets: PYTHONDONTWRITEBYTECODE=1, PYTHONUNBUFFERED=1, WORKDIR=/app

    builder
        Copies requirements.txt
        Installs Python dependencies into /usr/local to avoid reinstall on code changes

    final
        Copies installed packages from builder
        Copies application source code
        Creates non-root user `appuser`
        Exposes port 8000
        ENTRYPOINT: ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "4"]

Multi-stage rationale:
    Keeps the final image lean by not including build tools.
    Only the compiled .so files and installed packages are carried forward.
"""

#!/usr/bin/env bash
set -euo pipefail
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.production}"

# Free Render services cannot run a dedicated pre-deploy command.
python manage.py release_database
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}"

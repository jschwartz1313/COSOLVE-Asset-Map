#!/usr/bin/env bash
set -euo pipefail
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.production}"

case "$#:${1:-}" in
  0:) python manage.py release_database ;; # Free Render has no separate release job.
  1:--check-only) python manage.py release_database --check-only ;;
  *) printf 'Usage: bash start.sh [--check-only]\n' >&2; exit 2 ;;
esac
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}"

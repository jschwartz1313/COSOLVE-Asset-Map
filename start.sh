#!/usr/bin/env bash
set -euo pipefail
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.production}"
if [[ "$DJANGO_SETTINGS_MODULE" != config.settings.production ]]; then
  printf 'start.sh requires config.settings.production.\n' >&2
  exit 2
fi

case "$#:${1:-}" in
  0:) python manage.py release_database ;;
  1:--check-only) python manage.py release_database --check-only ;;
  *) printf 'Usage: bash start.sh [--check-only]\n' >&2; exit 2 ;;
esac
# Skip a second Django startup on the private service. If unset, Django also reads .env.
if [[ "${REQUIRE_SITE_LOGIN:-}" != true ]]; then
  python manage.py check_public_launch --if-public
fi
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}"

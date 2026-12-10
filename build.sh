#!/usr/bin/env bash
set -euo pipefail
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.production}"

python -m pip install --upgrade 'pip>=26.2,<27'
python -m pip install -e .
python manage.py collectstatic --noinput

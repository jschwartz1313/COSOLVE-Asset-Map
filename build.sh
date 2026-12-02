#!/usr/bin/env bash
set -euo pipefail

python -m pip install --upgrade 'pip>=26.2,<27'
python -m pip install -e .
python manage.py collectstatic --noinput

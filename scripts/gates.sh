#!/usr/bin/env bash
# Gates: lint (ruff), checks do Django, migrations em dia e testes (pytest) contra PostgreSQL real. Propaga falhas.
set -euo pipefail
. "$(dirname "$0")/env.sh"
docker compose build web
docker compose up -d --wait db
run() { docker compose run --rm --no-deps --entrypoint "" -w /app/src web "$@"; }
echo "== gate: ruff"; run ruff check .
echo "== gate: django check"; run python manage.py check
echo "== gate: migrations em dia"; run python manage.py makemigrations --check --dry-run
echo "== gate: pytest"; run pytest -q "$@"
echo "GATES OK"

#!/bin/sh
# Entrypoint dos containers. "web": migra, semeia (idempotente) e sobe o gunicorn. "worker": executa o loop de jobs.
set -eu
case "${1:-web}" in
  web)
    python manage.py wait_for_db
    # lock consultivo evita corrida entre réplicas na migração
    python manage.py migrate --noinput
    python manage.py seed
    exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers "${WEB_WORKERS:-4}" --threads "${WEB_THREADS:-8}" --timeout 60 --access-logfile -
    ;;
  worker)
    python manage.py wait_for_db
    exec python manage.py run_worker
    ;;
  *) exec "$@" ;;
esac

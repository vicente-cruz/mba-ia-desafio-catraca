#!/usr/bin/env bash
# Sobe tudo: build, migrations, seed idempotente e readiness real (healthcheck do web + curl em /healthz).
set -euo pipefail
. "$(dirname "$0")/env.sh"
docker compose up -d --build --wait --wait-timeout 240
for _ in $(seq 1 60); do
  if curl --noproxy "*" -fsS "$WEB/healthz" >/dev/null 2>&1; then
    echo "Catraca no ar. WEB=$WEB API=$API (projeto Compose: $COMPOSE_PROJECT_NAME)"; exit 0
  fi
  sleep 1
done
echo "readiness falhou em $WEB/healthz" >&2; exit 1

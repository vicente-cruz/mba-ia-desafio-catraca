#!/usr/bin/env bash
# Derruba os serviços do projeto. Use --clean para apagar também o volume do banco.
set -euo pipefail
. "$(dirname "$0")/env.sh"
if [ "${1:-}" = "--clean" ]; then docker compose down --remove-orphans --volumes; else docker compose down --remove-orphans; fi

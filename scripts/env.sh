#!/usr/bin/env bash
# Resolve isolamento: nome do projeto Compose e porta. Worktrees git recebem valores derivados do caminho.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export ROOT
if [ -f "$ROOT/.env.local" ]; then set -a; . "$ROOT/.env.local"; set +a; fi
if [ -z "${COMPOSE_PROJECT_NAME:-}" ] || [ -z "${CATRACA_WEB_PORT:-}" ]; then
  if [ "$(git -C "$ROOT" rev-parse --git-dir 2>/dev/null)" != "$(git -C "$ROOT" rev-parse --git-common-dir 2>/dev/null)" ]; then
    H=$(printf '%s' "$ROOT" | cksum | cut -d' ' -f1)
    : "${COMPOSE_PROJECT_NAME:=catraca-wt-$H}"
    : "${CATRACA_WEB_PORT:=$((8100 + H % 800))}"
  else
    : "${COMPOSE_PROJECT_NAME:=catraca}"
    : "${CATRACA_WEB_PORT:=8000}"
  fi
fi
export COMPOSE_PROJECT_NAME CATRACA_WEB_PORT
export WEB="http://localhost:${CATRACA_WEB_PORT}" API="http://localhost:${CATRACA_WEB_PORT}"
cd "$ROOT"
export NO_PROXY="localhost,127.0.0.1${NO_PROXY:+,$NO_PROXY}" no_proxy="localhost,127.0.0.1${no_proxy:+,$no_proxy}"

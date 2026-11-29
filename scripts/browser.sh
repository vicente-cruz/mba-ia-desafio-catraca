#!/usr/bin/env bash
# Executa um script Node de Playwright em container oficial (Chromium incluído), na rede do host.
# Uso: scripts/browser.sh caminho/do/script.mjs   (o script usa: import {createRequire} from 'module'; const {chromium}=createRequire('/pwcache/')('playwright'))
# Screenshots: salve sob o diretório do repositório (montado em /work).
set -euo pipefail
. "$(dirname "$0")/env.sh"
SCRIPT="$1"; shift || true
docker run --rm --network host --ipc=host \
  -e HTTP_PROXY="${HTTP_PROXY:-}" -e HTTPS_PROXY="${HTTPS_PROXY:-}" -e NO_PROXY="localhost,127.0.0.1" \
  -e CATRACA_WEB="$WEB" -e PW_VER=1.60.0 \
  -v "$ROOT":/work -v catraca-pw-cache:/pwcache -w /work \
  mcr.microsoft.com/playwright:v1.60.0-noble \
  sh -c 'cd /pwcache && [ -d node_modules/playwright ] || (npm init -y >/dev/null && npm i playwright@$PW_VER >/dev/null 2>&1); cd /work && NODE_PATH=/pwcache/node_modules node "$0" "$@"' "$SCRIPT" "$@"

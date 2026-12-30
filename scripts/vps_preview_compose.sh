#!/usr/bin/env bash
set -euo pipefail

if [[ "$(uname -s)" != Linux ]]; then
    echo "Run this script on the Linux VPS, not the Mac."
    exit 1
fi

cd "$(dirname "$0")/.."

exec sudo env HOME="$HOME" docker compose \
  --project-name resumepilot \
  --env-file "$HOME/ResumePilot-Private/openai-runtime.env" \
  -f compose.staging.yaml \
  -f compose.security.yaml \
  -f compose.postgres.yaml \
  -f compose.hardening.yaml \
  -f compose.storage.yaml \
  -f compose.storage-gateway.yaml \
  -f compose.storage-runtime.yaml \
  -f compose.storage-worker.yaml \
  -f compose.openai-runtime.yaml \
  -f compose.vps-preview.yaml \
  "$@"

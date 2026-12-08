#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# Isolate test data and prevent accidental provider access.
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
chmod 700 "$work"
# Canonicalize the newly created private directory, not user-supplied storage paths.
work=$(cd "$work" && pwd -P)
export RESUMEPILOT_DATABASE="$work/staging.sqlite"
export RESUMEPILOT_TEMP_STORAGE="$work/uploads"
export RESUMEPILOT_TEST_BYPASS_AUTH=0 RESUMEPILOT_RECOVER_STALE_ON_STARTUP=0
export RESUMEPILOT_ENABLE_OPENAI=0 RESUMEPILOT_ENABLE_AI_WORKER=0 RESUMEPILOT_ENABLE_WORKER_LOOP=0 RESUMEPILOT_ENABLE_BULK_SCHEDULER=0
unset OPENAI_API_KEY STRIPE_SECRET_KEY STRIPE_WEBHOOK_SECRET
(cd backend && .venv/bin/python -m app.deployment_check && .venv/bin/python -m pytest tests -q)
(cd frontend && npm test -- --run && npm run build)
git diff --check
printf '\nLocal staging verification passed. Not a production launch approval.\n'

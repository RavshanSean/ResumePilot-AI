# Paid OpenAI runtime

The HTTP matcher and standalone workers share the approved model, provider
attempt counter and PostgreSQL reservation budget. The opt-in Compose overlay
`compose.openai-runtime.yaml` requires values supplied from a private env file
outside Git. Preserve existing deployment Compose files and append this overlay;
supply the approved provider env to Compose (e.g. `--env-file`).

The local setup tool uses the existing default GPT-6 Luna and conservatively
reserves USD 0.30 per attempt based on the documented maximum model context and
the application's maximum output. The reservation is not measured invoice usage;
it is deliberately conservative and is never automatically refunded. It is not
a provider-enforced dollar cap. Set project-level spending controls independently
and review API usage, model capabilities, price changes and reservation capacity
before enabling public purchases. The daily and monthly reservation limits and
daily attempt cap are operator-approved.

The API key is kept in a private mode-0600 file, not the repository. The backend
and workers receive the same values; the frontend receives no provider key.
Do not paste Docker inspect output or resolved Compose configuration into chat.
The local script verifies model access, existing networks and volumes, refreshes
only the backend, and performs a synthetic paid matcher smoke before starting
workers. Existing PostgreSQL/S3 data is not migrated or replaced.

For an emergency stop, stop the standalone workers and disable paid inference
for the backend using the deployment environment before recreating it. A change
to a host env file alone cannot stop already-running containers.

## Cost-protected launch configuration

Paid requests are restricted to GPT-6 Luna, one text-only JSON completion,
standard service tier, no reasoning, no tools, and no provider response storage.
Both HTTP and independent-worker paths reserve from the same durable database.
The request guard rejects a serialized message envelope exceeding 20,000 UTF-8
bytes (with 2,048 tokens of conservative framing allowance), and limits output
to 1,500 tokens (1,200 on the HTTP path). Oversized requests fail without a paid
provider attempt or a consumed credit; workers continue with other resumes.
Provider-reported usage is checked before success; failures still consume
the attempt reservation and never trigger an automatic provider retry.

Published Luna standard rates reviewed December 28, 2026: USD 0.10 per million
input tokens, 0.125 for cache writes, and 0.50 for output. With a further 10%
regional allowance, the local upper estimate is 3,857 micro-USD per attempt;
the minimum configured reservation is 4,000 micro-USD (USD 0.004).
See https://developers.openai.com/api/docs/models/gpt-6-luna .
The byte bound and framing allowance are not an exact server tokenizer or
provider-enforced invoice limit. Verify actual usage and provider pricing;
monitor cost_guard_violation operational events. Stop paid processing if
metering or pricing unexpectedly changes.

Do not replace the existing private environment or start workers just to test
this code. For the next reviewed deployment, keep the previously approved
daily/monthly reservations and daily attempt cap unless the owner explicitly
changes them. The per-call reservation can then be set to 4000, in both HTTP
and worker container environments, after releasing this guard to both paths.
Older containers may continue reserving more until they are recreated.

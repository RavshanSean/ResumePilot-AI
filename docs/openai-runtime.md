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

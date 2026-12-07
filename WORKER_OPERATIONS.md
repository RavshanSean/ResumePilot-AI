# Worker operations

Use a single standalone worker initially. Do not enable live processing until staging and provider budget validation are complete.

From backend, the explicit entry point is `.venv/bin/python -m app.worker_cli --confirm-live --max-jobs 1`.
Existing worker and provider feature flags and credentials are still required.
SIGTERM and SIGINT request a stop before the next job; an active job may continue until settlement or failure. Configure a supervisor shutdown grace period appropriate to the maximum job duration. Do not automatically restart failed jobs or expired leases. Exit code 1 indicates failure, 130 indicates an observed stop request, and 0 indicates normal bounded completion. Inspect job state and credit settlement before restarting. Never log candidate contents or secrets.

This command does not install a supervisor or resolve lease expiry during long provider calls.

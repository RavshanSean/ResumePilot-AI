# Scalable AI workers

The existing PostgreSQL transaction lock still serializes database mutations;
provider processing is independent and runs concurrently across worker containers.
Claims prioritize accounts with fewer current leases. Expired staged jobs are
interrupted and reserved credits refunded once, never automatically reissued.
Uncertain provider results can incur upstream cost; no at-most-once guarantee
is claimed for the external provider. The existing global call/day and
monetary reservation caps still apply across HTTP and worker processes.

The worker CLI is opt-in. Run `python3 scripts/manage_ai_workers.py --confirm-live --workers 2`
only after verifying the approved model, per-call ceiling, daily/monthly limits,
and public launch configuration. Worker containers have no published ports,
use backend network membership (not the direct object-storage network), and
use the current backend's restricted credentials. A provider error pauses the
affected worker after settlement; it does not automatically restart. Stop via
`python3 scripts/manage_ai_workers.py --stop`. Inspect stopped workers before
removing/recreating them. Do not enable startup stale-batch recovery when paid
workers are running.

Existing synchronous analysis is unchanged. Bulk scheduled and explicitly
staged async jobs use the new workers. No frontend changes. No automatic Stripe
live activation.

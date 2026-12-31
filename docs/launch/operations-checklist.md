# Operational service health

The API, frontend, database, parser, scanner, object gateway and workers
have distinct failure modes. A successful frontend response alone does
not certify the full analysis pipeline.

| Signal | What to investigate |
| --- | --- |
| API health fails | Service startup, database and required dependencies |
| Jobs remain queued | Worker availability, claims and provider allowance |
| Malware scan refuses input | Scanner availability and signature freshness |
| Object operations fail | Gateway connectivity, authentication and capacity |
| Credits do not settle | Job/payment state, deduplication and transaction logs |
| Backup becomes stale | Scheduler, backup destination and restore evidence |
| Deletion queue grows | Storage availability, worker leases and retries |

Use aggregate metrics and redacted error categories first. Never paste
unredacted environment output, connection strings, bearer tokens or
customer documents into support channels. Distinguish a failed deployment
from a transient dependency outage before changing code or restarting
services indiscriminately.

Keep the administration interface private and require appropriate access.
Record an incident timeline, the corrective change and a repeatable
synthetic acceptance check.

## Preview deployment checks

After a targeted backend update, allow bounded startup time and retry
health checks; a transient reverse-proxy 502 is not evidence of permanent
failure. If health does not recover, inspect the changed service and
verify that its dependencies remained running. Do not restart or delete
unrelated data services as a default response.

The audience analytics PostgreSQL compatibility correction was verified
with two permitted synthetic page views and one heartbeat. The endpoint
returned HTTP 204 for all three requests, the database recorded two
views, and the paid-processing emergency stop remained set. Repeat the
database assertion as well as checking HTTP status: a best-effort
endpoint can return success without creating an analytics record.

Administrator monitoring and operational email alerts still require
deployment and acceptance in the server environment.

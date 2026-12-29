# Independent AI workers

Queued analysis can run in independent worker containers rather than tying
the full processing lifecycle to one API request. The worker code includes
claiming, execution, settlement, recovery and monitoring responsibilities.

Read [scalable worker operations](../scalable-ai-workers.md) and
[OpenAI runtime configuration](../openai-runtime.md) before starting workers.

## Starting and stopping

Before paid activation, verify that the deployed worker and API use the
intended database, object gateway, parser, scanner and provider settings.
Start with a small number of workers and a synthetic queued job. Verify one
successful settlement and a controlled failure before adding capacity.

Do not increase worker count simply because there is a queue: database
contention, scanner/parser capacity, memory and provider allowance may be
the actual bottleneck. Watch stale claims, retry behavior, queue age and
budget reservations. An unhealthy dependency should block new paid work
rather than cause an uncontrolled retry loop.

A successful preflight verifies configuration; it does not by itself prove
that an actual paid analysis completed. Record both separately.

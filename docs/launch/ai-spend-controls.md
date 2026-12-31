# Paid AI spend controls

The paid-request envelope in
[provider_cost.py](../../backend/app/provider_cost.py) is deliberately
restrictive. It approves GPT-6 Luna, text-only request messages, a
20,000-byte serialized message limit, a 2,048-token framing allowance and
a maximum of 1,500 completion tokens. Usage is checked after the response.

The current planning ceiling is 4,000 micro-USD (USD 0.004) per attempt.
This is a local estimate, not a provider-enforced price or a guarantee
that an actual request costs that amount.

The provider budget layer limits shared requests and reservations.
Configure daily and monthly allowance and maximum daily attempts in the
private runtime configuration. Use the same approved model and matching
cost assumptions for the API and independent workers.

Before selling credits, verify current provider rates and compare
observed usage and charges with estimated reservations. Failed requests,
retries, free credits, unexpected provider charges and operational expenses
can reduce margin. Stop or restrict paid work if pricing changes or the
cost assumptions cease to hold. Never expose the provider key in the
browser.

## Deployed preview safety

The controlled provider and queued-analysis test succeeded using the
approved configured model. After the deployment regression check, the
application emergency stop was confirmed active. AI health or an enabled
analysis interface does not mean continuous paid processing is authorized.

Keep paid execution stopped outside controlled testing. Before activating
workers, validate the approved model, provider account allowance,
application reservation limits and actual settlement/recovery behavior.
A backup window must never bypass the paid-work stop or restart a
previously stopped worker unexpectedly.

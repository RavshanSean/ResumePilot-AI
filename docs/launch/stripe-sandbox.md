# Stripe sandbox checkout

Use the ResumePilot Stripe sandbox, not another application's Stripe account.
Keep the test API key and signing secret private. Default staging does not
enable customer charging.

The hosted checkout transfers payment handling to Stripe. The application
tracks an order and verifies signed webhook data before increasing the
appropriate account's credit balance. Replayed events must not grant an
extra balance.

The repository includes
[scripts/stripe_sandbox_smoke.py](../../scripts/stripe_sandbox_smoke.py)
for isolated test-mode acceptance. Use a synthetic customer and Stripe
test card details, not a real card. Verify the initial balance, one
successful payment, the exact credit increase and duplicate webhook
handling. Confirm that the disposable environment was cleaned up.

Treat a browser success redirect as informational, not proof of settlement.
The backend must validate the webhook and stored order details. A successful
sandbox payment proves neither live account approval nor production
PostgreSQL webhook delivery.

See [payment integration](../../PAYMENT_INTEGRATION.md) for the current
pricing proposal and live-payment limitations.

## Deployment checkpoint

The isolated local sandbox checkout and duplicate-event acceptance were
performed. The server preview keeps checkout disabled; a local sandbox
pass does not establish that externally delivered signed webhooks work
against the deployed PostgreSQL runtime.

Next, configure a narrowly scoped sandbox endpoint and credentials.
Verify payment initiation, exact credited balance, replay handling,
delayed events, reconciliation and refund/dispute behavior with test
customers. Keep live keys and charging disabled until account
verification, actual pricing approval and explicit release approval.

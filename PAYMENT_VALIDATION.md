# Payment release gates

Offline configuration checks: from backend run `.venv/bin/python -m app.payment_preflight`.
This standalone check assumes Stripe and the environment names STRIPE_SECRET_KEY and STRIPE_WEBHOOK_SECRET. Reconcile these with the existing billing adapter before integration. It does not verify credentials or enable payments. The optional --live flag only changes format checks.

Before release, verify in a separate test environment:

- Server-controlled prices, currencies and credit quantities.
- Verified webhook signatures using raw request bodies.
- Idempotent credit grants under duplicate and concurrent events.
- Rejection of unpaid, mismatched or unrelated checkout sessions.
- Refund and dispute handling, reconciliation and recovery.
- No card data or payment secrets in application storage or logs.
- Test-mode checkout and webhook delivery before explicit live approval.

Do not put secrets in Git. Do not enable live billing until these gates pass.

Cost-protected package gate: verify the approved Luna request envelope and
both provider paths, the shared UTC-day/month reservation cap, usage validation,
oversize rejection/refunded credit, and proposed server-controlled prices
using offline regression tests before enabling live payments. Keep the existing
sandbox test script for end-to-end re-verification. Pricing remains proposed.

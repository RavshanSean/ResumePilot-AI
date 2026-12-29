# Stripe sandbox integration
Default staging remains payment-disabled. Optional compose.payments.yaml requires privately exported Stripe test credentials. Never commit secrets or use live keys. Use Stripe CLI test webhook forwarding to localhost:8080/api/billing/webhook; configure its signing secret. Use synthetic accounts only. Verify checkout, signed webhook, duplicate delivery and credit balance. Prices remain provisional. Live checkout, refund/dispute reconciliation, rate limits and production security review remain launch blockers. No card data is handled by our application.

## Launch price proposal (sandbox only)

100 credits: USD 1.99; 500: USD 6.99; 1500: USD 19.99. One completed
analysis consumes one credit. The frontend reads these amounts from the
backend; no UI redesign is needed. Checkout limits accepted methods to cards.
The local package gate budgets 6% + USD 0.30 for payment processing, two
USD 0.004 AI attempts per credit, and at least 20% gross contribution after
those allowances. Published standard domestic card pricing is 2.9% + USD
0.30; see https://stripe.com/payments/pricing . Actual fees, tax, hosting,
support, free credits, failed attempts, disputes and refunds can differ.
Contribution is not net profit and two attempts per credit is an economic
planning allowance, not an enforced per-customer failure count. Global paid
attempt and dollar limits are still enforced by the backend. The owner must
approve these prices before real charges are enabled.

No live checkout enabled here. Before activation, verify account status,
public HTTPS, Stripe-side reconciliation and refund/dispute handling, webhook
delivery to PostgreSQL, applicable obligations, and operational capacity.

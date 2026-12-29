# Credit packages and cost assumptions

These are the **sandbox-only, provisional** packages implemented in
[commercial_pricing.py](../../backend/app/commercial_pricing.py).
They are not authorization to charge real customers.

| Package | Credits | Price (USD) | Payment reserve | AI reserve | Remaining contribution |
| --- | ---: | ---: | ---: | ---: | ---: |
| Starter | 100 | 1.99 | 0.42 | 0.80 | 0.77 |
| Growth | 500 | 6.99 | 0.72 | 4.00 | 2.27 |
| Pro | 1,500 | 19.99 | 1.50 | 12.00 | 6.49 |

The figures apply the repository's planning allowances: 6% of sale price
rounded up to a cent plus 30 cents, and two attempts per credit at USD
0.004 per attempt. The implementation requires at least 20% contribution
after those allowances.

Contribution is not profit: hosting, taxes, support, storage, refunds,
disputes and unpriced usage are excluded. The two-attempt allowance is not
a per-customer enforced retry cap. One completed analysis consumes one
credit; a payment buys an account credit balance rather than raw provider
tokens.

Verify actual fees, current model pricing, retry rates and eligibility for
the chosen payment arrangement before approving a live price.

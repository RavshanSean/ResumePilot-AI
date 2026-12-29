# Public launch gates

This checklist documents the remaining acceptance criteria. Do not mark a
box complete merely because code was committed.

## Deployment

- [ ] Public domain and HTTPS configured on the selected server.
- [ ] Private database, storage, parser and scanner access verified.
- [ ] Coordinated backup restored in a separate environment.
- [ ] Synthetic end-to-end queued analysis succeeds in that environment.
- [ ] Resource limits, provider allowance and alert delivery verified.

## Payments and customer readiness

- [ ] Stripe live account eligibility and identity verification completed.
- [ ] Actual operating costs and proposed prices reviewed and approved.
- [ ] Signed webhook settlement and duplicate delivery verified against
  the production database configuration in an isolated test.
- [ ] Refund/dispute and reconciliation process tested.
- [ ] Customer terms, privacy, retention and applicable employment-use
  obligations reviewed.
- [ ] Explicit owner approval to accept real charges.

Record evidence for each completed item in private operating records.
Public documentation must not contain secret keys, customer data,
unredacted infrastructure settings or personal verification documents.

A controlled release may expose a payment-disabled demonstration before
commercial activation only if its privacy and security gates are met.

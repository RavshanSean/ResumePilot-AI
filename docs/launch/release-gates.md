# Public launch gates

This checklist distinguishes verified private-preview milestones from
remaining production acceptance. Passing code tests or deploying
containers does not alone authorize public access or real payments.

## Private preview — completed

- [x] Server, domain and TLS setup; private application deployment.
- [x] Private database, object gateway, scanner and parser exercised.
- [x] Synthetic queued analysis and candidate-library workflow.
- [x] Coordinated snapshot restored in isolated database/storage services.
- [x] Original synthetic PDF integrity checked after restoration.
- [x] Automatic encrypted preview backup created and decrypted off-host.
- [x] Audience analytics PostgreSQL regression verified.

## Public customer readiness — remaining

- [ ] Resolve hosted backend CI failures and investigate skipped tests.
- [ ] Complete desktop/mobile frontend and all button/workflow acceptance.
- [ ] Configure real account verification/reset and customer support delivery.
- [ ] Deploy and verify private administrator dashboard and alert delivery.
- [ ] Verify encryption at rest, ingress/rate limits and production security.
- [ ] Validate worker crash recovery, production load and spending safeguards.
- [ ] Adapt backup automation for active workers; verify off-host scheduling,
  retention, alerts and full runtime recovery.
- [ ] Complete customer policies, privacy and employment-use compliance review.
- [ ] Explicitly approve payment-disabled public preview, if desired.

## Payments — additional gates

- [ ] Verify live account eligibility and identity.
- [ ] Review actual operating costs and approve prices.
- [ ] Confirm signed sandbox webhook settlement and duplicate delivery against
  the deployed database configuration.
- [ ] Test reconciliation, refunds and disputes.
- [ ] Obtain explicit owner approval before accepting real charges.

Record detailed evidence in private operating records. Never publish
secrets, customer information, infrastructure credentials or recovery keys.
See [preview acceptance](preview-acceptance.md) and
[frontend acceptance](frontend-acceptance.md).

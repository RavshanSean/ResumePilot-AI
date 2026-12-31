# Deployment and launch preparation

The application has been deployed to a private server preview. This is not authorization to expose customer data or charge real payment methods.

## Deployment baseline

- React and FastAPI run as containers behind a restricted reverse proxy.
- PostgreSQL, the isolated parser, malware scanner and private S3-compatible storage are separate internal services.
- A reproducible preview wrapper is available at [scripts/vps_preview_compose.sh](scripts/vps_preview_compose.sh).
- The preview deliberately disables checkout and continuous paid AI processing.
- Private environment files, access configuration and recovery keys remain outside Git.

## Update procedure

1. Start with a clean working tree and a known reviewed revision.
2. Fetch the intended branch and fast-forward only; stop if the expected revision differs.
3. Rebuild only services affected by the change where practical. Preserve data volumes.
4. Verify service health, the changed endpoint or workflow and the configured paid-processing stop.
5. If an update fails, keep the preview private and investigate before changing database state or rolling back across new transactions.

The private preview has passed controlled synthetic analysis and a coordinated backup restoration exercise. See [private preview acceptance](docs/launch/preview-acceptance.md) for the scope and remaining tests.

## Before public use

- Verify storage encryption at rest, restricted ingress and production abuse protection.
- Complete customer and administrator acceptance, including real email delivery.
- Validate continuous worker recovery, resource limits and actual spending.
- Adapt scheduled backups to production workers and verify recovery after configuration changes.
- Complete isolated payment acceptance, required customer policies and applicable employment-use review.
- Obtain explicit launch approval. See [release gates](docs/launch/release-gates.md).

Do not place secrets, applicant documents, private operating records or backup archives in the repository.

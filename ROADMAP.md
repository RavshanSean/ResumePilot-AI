# ResumePilot AI — Development and Release Roadmap

Updated at the December 2026 private deployment checkpoint.

ResumePilot AI is an evidence-assisted, human-led review application.
It organizes documents and evidence; it does not make hiring or rejection
decisions. The customer interface has been deployed privately, not
released commercially.

## 1. Core application — implemented

- [x] React, TypeScript, Vite and FastAPI application.
- [x] Registration, authentication, session restoration and account recovery routes.
- [x] PDF/DOCX validation, extraction, bulk uploads and durable queued processing.
- [x] Evidence validation, human-managed review folders, history and saved originals.
- [x] Credit accounting, atomic reservations, fenced workers and retry safeguards.
- [x] Ollama development and opt-in OpenAI provider integration.
- [ ] Complete deployed customer acceptance and email delivery.

## 2. Data, infrastructure and security — private preview

- [x] PostgreSQL migration and restricted application database role.
- [x] Private S3-compatible object storage and lifecycle maintenance.
- [x] Isolated document parser and malware scanning.
- [x] Server deployment, reverse proxy, TLS and restricted preview access.
- [x] Synthetic analysis, original download and candidate-folder operations.
- [x] PostgreSQL-compatible audience analytics regression verified.
- [ ] Final production volume encryption, abuse protection and security review.
- [ ] Load, stress, failure and worker recovery acceptance.

## 3. Backups and operational recovery — preview verified

- [x] Coordinated PostgreSQL, local volume and object-storage backup.
- [x] Encrypted archive and checksum-verified off-server copy.
- [x] Isolated database/object recovery; 37 tables and synthetic original PDF verified.
- [x] Daily encrypted preview backup timer and off-server decryption acceptance.
- [ ] Production worker-aware write boundary and backup scheduling.
- [ ] Automated off-server transfer, retention, alerting and runtime configuration recovery.
- [ ] Review recovery-key rotation and deletion/retention guarantees.

## 4. Customer frontend, accounts and support — acceptance pending

- [x] Customer dashboard, account UI, library and billing interface implemented.
- [x] Verification/reset endpoints and screens implemented.
- [x] Persistent support ticket foundation and support UI implemented.
- [ ] Verify all buttons and links without redesigning the approved interface.
- [ ] Configure SMTP and verify verification/reset delivery and token handling.
- [ ] Enable and test authorized customer support delivery and replies.
- [ ] Verify mobile, loading, error, empty and disabled states.

## 5. Admin, monitoring and CI — acceptance pending

- [x] Private MFA-protected administration and operational reporting foundation.
- [x] Security, storage and AI-spending monitoring implementation.
- [x] Frontend hosted CI tests and production build passed at checkpoint.
- [ ] Repair hosted backend CI scanner/test-path failures without weakening production security.
- [ ] Investigate skipped integration tests and run a full regression.
- [ ] Deploy and verify private administration and operational email alerts.
- [ ] Monitor backup freshness, failures, resource capacity and worker state.

## 6. AI worker production readiness

- [x] Controlled provider and queued worker analysis verified.
- [x] Persistent budget reservations, approved model and emergency stop.
- [ ] Configure continuous production workers with safe supervision and graceful drain.
- [ ] Test worker recovery, provider cost reconciliation and production load.
- [ ] Keep paid processing stopped until explicitly authorized.

## 7. Payments and commercial readiness

- [x] Prepaid credit packages, no subscriptions.
- [x] Stripe sandbox integration, signed settlement and duplicate-event protection.
- [x] Isolated local sandbox checkout and replay acceptance.
- [ ] Deployed sandbox checkout, webhook and reconciliation acceptance.
- [ ] Refund/dispute testing, verified account eligibility and final cost-based pricing.
- [ ] Customer terms, privacy, retention, refund policies and applicable employment-use review.
- [ ] Applicable business and tax obligations.
- [ ] Explicit live charging approval.

## 8. Release

- [ ] Complete [public launch gates](docs/launch/release-gates.md).
- [ ] Confirm private administration, recovery and continuous operational readiness.
- [ ] Approve a controlled public beta with charges disabled if appropriate.
- [ ] Explicitly activate live payments only after payment acceptance.
- [ ] Commercial launch.

## Permanent rules

- Keep applicant documents, customer information, keys and private operating records out of Git.
- Do not store card numbers or CVV.
- Do not automatically reject applicants.
- Keep optional paid features disabled until validated and authorized.
- Record evidence for each completed gate; a commit is not proof of production acceptance.

The historical implementation batches remain available in Git history.
See [preview acceptance](docs/launch/preview-acceptance.md) for evidence
and [README](README.md) for documentation.

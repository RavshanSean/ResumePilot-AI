# ResumePilot AI

ResumePilot AI is a human-led resume screening and review web application.
It helps recruiters organize resumes, extract document evidence, submit
analysis jobs and review results against job-related requirements.
It does not make hiring or rejection decisions.

## Technology

- **Frontend:** React, TypeScript, Vite and Tailwind CSS.
- **Backend:** Python and FastAPI.
- **Data:** PostgreSQL runtime with SQLite development and migration support.
- **Documents:** PDF/DOCX parsing, upload validation and malware screening.
- **Storage:** private local and S3-compatible object storage.
- **Processing:** queued AI analysis and independent workers.
- **Billing:** credit packages and Stripe sandbox checkout.

Optional components depend on explicit runtime configuration. The application now runs in a private server preview with PostgreSQL,
private object storage and isolated document services. The preview is not
publicly released or accepting live payments.

## Start locally

Prerequisites: Node.js 22+ and Python 3.12+. For basic local development,
run the following commands in separate terminals from the repository root.

Backend:

```sh
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
cd backend
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:

```sh
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. The API is at http://127.0.0.1:8000.
For configured Docker staging, review [DOCKER_STAGING.md](DOCKER_STAGING.md).
Do not expose the development servers publicly or enable paid features
without completing the operational checks.

## Review workflow

1. Enter job-related requirements and upload supported resumes.
2. Validate documents and extract evidence.
3. Submit eligible analysis work through the configured processing path.
4. Inspect the original and extracted evidence.
5. Use Review First and Needs Review as human-managed review categories.

Reviewers are responsible for final decisions. Treat ambiguous or missing
evidence as uncertainty. Uploaded resumes may contain personal data.

## Documentation

| Guide | Purpose |
| --- | --- |
| [Architecture](docs/launch/architecture.md) | Services and system boundaries |
| [Human review](docs/launch/human-review.md) | Intended use and limitations |
| [Uploads](docs/launch/upload-workflow.md) | Document and bulk processing |
| [Identity and privacy](docs/launch/identity-and-privacy.md) | Access and data boundaries |
| [PostgreSQL](docs/launch/postgresql.md) | Migration and data safety |
| [Private storage](docs/launch/private-storage.md) | Lifecycle and integrity |
| [Workers](docs/launch/worker-operation.md) | Independent job processing |
| [AI spend](docs/launch/ai-spend-controls.md) | Paid request safeguards |
| [Credit economics](docs/launch/credit-economics.md) | Provisional sandbox pricing |
| [Stripe sandbox](docs/launch/stripe-sandbox.md) | Checkout acceptance |
| [Backup and restore](docs/launch/backup-and-restore.md) | Coordinated recovery checks |
| [Automated backups](docs/launch/automated-backups.md) | Encrypted backup automation and key separation |
| [Private preview acceptance](docs/launch/preview-acceptance.md) | Verified deployment evidence and limitations |
| [Frontend acceptance](docs/launch/frontend-acceptance.md) | Account, workspace and customer-service workflows |
| [Roadmap](ROADMAP.md) | Current implementation and release gates |
| [Operations](docs/launch/operations-checklist.md) | Service health |
| [Deployment](docs/launch/deployment-readiness.md) | Public server prerequisites |
| [Release gates](docs/launch/release-gates.md) | Remaining launch acceptance |

Additional implementation guides: [payment integration](PAYMENT_INTEGRATION.md),
[storage security](STORAGE_SECURITY.md), [worker operations](WORKER_OPERATIONS.md)
and [request limits](REQUEST_LIMITS.md).

## Development checks

```sh
cd backend
.venv/bin/python -m pytest -q
```

```sh
cd frontend
npm test
npm run build
```

Use isolated test configuration for tests involving database, storage and
billing. Never use real applicant documents or customer payment methods
as fixtures. Passing tests do not substitute for validating the deployed
configuration.

## Release status

The private VPS preview has passed controlled synthetic queued analysis,
candidate-library operations, PostgreSQL audience regression testing and
isolated coordinated recovery of database records and an original PDF.
An encrypted backup was copied off-server, and the initial automated
preview backup was successfully decrypted and checksum-verified.

Remaining gates include hosted backend CI repair, customer functionality
and production email, private administration and alert delivery,
worker-aware backup scheduling, actual spending/load validation, Stripe
server acceptance, security and customer policies. Continuous paid AI
processing and live payments are intentionally disabled. See the
[launch checklist](docs/launch/release-gates.md) and [roadmap](ROADMAP.md).

## Hosted infrastructure

ResumePilot AI runs privately on Hostinger using Docker,
PostgreSQL, SeaweedFS, isolated document parsing and malware screening.
The hosted application does not require the development Mac to remain on.
Public launch and availability acceptance remain pending.

## Customer support

The authenticated support form has successfully delivered
a test message through EmailJS. Server-side private-key enforcement
was also tested successfully. Provider credentials remain server-side.

## Account security

Email verification and password reset were successfully
exercised in the private preview. Production HTTPS links and account
recovery acceptance must be rechecked before public launch.

## Private administration

The administration console is deployed on the VPS and accessed
through a private SSH tunnel. Password and authenticator sign-in passed.
Unauthenticated dashboard data requests returned HTTP 401.

## Admin database integration

The admin service successfully connected to PostgreSQL
and detected 37 tables. Decimal JSON serialization was corrected
and passed a focused local test. VPS deployment and authenticated
dashboard data verification are still pending.

## Disaster recovery

Manual encrypted backups, isolated recovery and an off-server
backup copy were verified. Daily encrypted backup automation was enabled
for 03:00 America/New_York. Initial automated archive decryption and
checksum validation passed. Ongoing off-server retention and alerting
remain acceptance requirements.

## Remaining production milestones

- [ ] Verify admin dashboard data and management operations.
- [ ] Configure and test operational alert delivery.
- [ ] Verify continuous backup and worker operation.
- [ ] Complete frontend and security acceptance.
- [ ] Resolve hosted CI failures.
- [ ] Confirm pricing and Stripe sandbox integration.
- [ ] Validate AI spending controls.
- [ ] Complete public HTTPS and policy acceptance.
- [ ] Enable controlled production launch.

## Operational alert deployment

Daily encrypted backups are scheduled every 24 hours.
The monitoring implementation allows two hours of scheduling grace.
Operational alerts use the fixed-recipient EmailJS support template,
separate from account verification and recovery. Worker startup,
live delivery and continuous monitoring must be verified on the VPS.

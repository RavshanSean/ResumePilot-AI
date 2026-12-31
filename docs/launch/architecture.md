# Application architecture

ResumePilot is a human-led resume review application. The React/TypeScript/Vite
frontend communicates with a FastAPI API. PDF and DOCX text extraction is
separate from evidence analysis and persistent review records.

| Layer | Responsibility |
| --- | --- |
| Frontend | Uploads, authentication, analysis progress, review and credit UI |
| API | Authenticated application operations, validation and job scheduling |
| Parser/scanner | Document extraction and malware screening |
| PostgreSQL | Users, jobs, credits, billing events and storage metadata |
| Private object storage | Temporary uploads and saved originals |
| AI workers | Claim queued work, analyze evidence and settle outcomes |
| Operations | Backup, recovery, lifecycle jobs and alerts |

The database and storage endpoint are separate private services. The public
entry point should be the HTTPS application, not the database, storage,
scanner, parser or administration ports.

A typical request moves from upload validation to queue staging, text
extraction and analysis. Results return with evidence for a human reviewer.
A successful analysis can settle a credit; failures must not silently grant
or consume credits incorrectly. Stripe payment settlement is a separate
business transaction, not part of the AI worker.

Deployment configuration determines which optional features are enabled.
Source code presence alone does not certify production readiness.

## Private preview topology

The application is running on a single privately accessed server. The
logical flow is HTTPS ingress/reverse proxy → frontend → authenticated API.
The API talks to PostgreSQL, an isolated scanner/parser, and the private
object gateway. Storage maintenance operates separately. Independent paid
workers and Stripe are intentionally not continuously active in the preview.

Only the intended HTTPS entry point should be publicly reachable after
release approval. Authentication, authorization, malware validation and
storage access must remain backend-enforced. An SSH preview tunnel is a
development access mechanism; it is not a dependency of future public
operation.

The controlled preview verification is documented in
[preview acceptance](preview-acceptance.md). The remaining production
boundary is described in [release gates](release-gates.md).

# Public deployment readiness

The application includes multiple Docker Compose overlays for staging,
security, PostgreSQL, object storage and payments. An ordinary static
website host alone does not run the entire stack. Use a server environment
that supports the required containers, resources and persistent volumes.

## Before exposing the application

- Choose the server and domain; confirm memory and disk capacity for the
  scanner, parser, database, storage and workers.
- Provision persistent data and private networks without publishing
  internal service ports.
- Set up HTTPS, the canonical application origin, firewall restrictions
  and protected administration access.
- Transfer secrets separately from Git using restricted server files.
- Restore and validate data in the intended environment before switching
  traffic. Do not overwrite the local backup.
- Confirm worker and storage lifecycle configuration, backup scheduling
  and alert delivery on the actual server.
- Run synthetic sign-in, analysis and payment acceptance as appropriate.

Keep live checkout disabled until the payment-specific release gates are
satisfied. A local passing test suite is not evidence that the domain,
TLS, remote backups or server resources have been provisioned.

## Private deployment checkpoint

The server infrastructure, domain/TLS setup and private application
preview have been configured. Backend and candidate-library tests,
audience regression acceptance, and a coordinated isolated restore
were completed with synthetic data. See
[preview acceptance](preview-acceptance.md).

Still required before public/customer use: live-volume encryption
verification, repair of hosted backend CI, complete customer-facing
functionality and account/support delivery, private administration and
alerting acceptance, production worker-aware backup scheduling,
off-host backup automation/retention, load and abuse testing,
payment acceptance, and required customer policies and employment-use
review. Avoid purchasing another hosting platform merely to duplicate
the existing server deployment.

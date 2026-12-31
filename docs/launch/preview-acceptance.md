# Private preview acceptance

Status at the December 2026 deployment checkpoint. Results below describe
controlled tests using synthetic data, not approval for live customers.

| Area | Verified result |
| --- | --- |
| Application deployment | Frontend and API started in a private server preview |
| Database | PostgreSQL health and 37-table isolated restoration |
| Document services | Malware scanning and isolated extraction exercised |
| Analysis | Controlled synthetic queued analysis completed |
| Candidate library | Evidence retrieval, review-folder movement and original download exercised |
| Audience analytics | Repeated views and heartbeat returned HTTP 204; two views recorded |
| Recovery | Coordinated encrypted backup restored in disposable services; original PDF size and digest matched |
| Off-server copy | Manual encrypted archive transfer and integrity check passed |
| Automation | Initial scheduled backup service run, off-server decryption and component checksums passed |
| Payments | Isolated local Stripe sandbox acceptance; server acceptance remains open |

## Automated checks

At the recorded deployment checkpoint, the local backend development
suite reported 566 passing tests and 10 skipped tests. The latest checked
GitHub Actions run at that checkpoint reported 36 passing frontend
tests and a successful frontend build. Backend CI separately reported
527 passing tests, 35 failures, 5 errors and 10 skipped tests. Failures
were largely associated with unavailable malware scanning and monitoring
tests expecting a container-specific path. Repair the test environment
without weakening production scanner requirements; local and CI results
must not be treated as equivalent.

## Explicit limitations

The preview is private, live checkout is disabled, continuous paid
processing remains disabled, and only the tested synthetic workflows
are accepted. Account email delivery, production administration,
worker-aware scheduled backups, off-host automation, load/security
testing and public launch approval remain outstanding.

See [release gates](release-gates.md) and
[frontend acceptance](frontend-acceptance.md).

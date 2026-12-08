# Staging release gates

Run `bash staging_verify.sh` locally with installed backend and frontend dependencies. This runs configuration preflight, automated tests and frontend build using isolated temporary paths. It does not provision a server or validate a live provider.

## Before exposing staging
- [ ] Choose hosting and confirm costs; use synthetic data only.
- [ ] Provision private encrypted persistent volumes for SQLite, journals, uploads and backups; verify restore.
- [ ] Configure HTTPS, same-origin routing, request size and rate limits; integrate and test middleware.
- [ ] Verify secret management, private permissions and authentication boundaries.
- [ ] Keep live AI and payment processing disabled until separately authorized.

## Before accepting real resumes or payments
- [ ] Validate supervised workers, lease duration, crash recovery and credit settlement.
- [ ] Complete interrupted upload resumption and browser-based recruiter workflow tests.
- [ ] Verify retention across temporary files, archives, evidence, backups and provider data.
- [ ] Run explicitly authorized synthetic live AI smoke test with spending limits.
- [ ] Validate actual payment adapter, sandbox checkout and signed webhook replay handling.
- [ ] Measure realistic PDF/DOCX workload latency, memory and disk consumption.
- [ ] Review employment screening, privacy, accessibility and notice obligations.
- [ ] Document rollback, monitoring and incident response without sensitive logs.

A passing test suite is not a production certification. Do not launch with unresolved release gates.

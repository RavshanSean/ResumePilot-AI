# Deployment preparation (staging only)

Do not expose real candidate data or enable paid processing yet.

## Offline preflight

From backend, configure explicit absolute private paths for RESUMEPILOT_DATABASE and RESUMEPILOT_TEMP_STORAGE, then run `.venv/bin/python -m app.deployment_check`. Keep test authentication bypass, startup recovery, bulk scheduling and live worker/provider flags disabled. A passing check is not a launch approval.

## Release gates

- [ ] Integrate persistent originals, history and candidate folders with authenticated endpoints and frontend; verify deletion and retention.
- [ ] Connect bulk results to human review; verify reload recovery and pagination.
- [ ] Configure encrypted storage and backups, restore testing, HTTPS, private filesystem permissions and secret management.
- [ ] Configure reverse proxy request limits, rate limits and same-origin frontend/API routing.
- [ ] Verify credit reservation, interrupted jobs, expiry, worker supervision and provider budget across concurrent processes.
- [ ] Run synthetic scale tests and representative valid PDF/DOCX tests; measure memory, latency and disk usage.
- [ ] Review applicable employment screening, privacy, accessibility and notice obligations before real use.
- [ ] Validate provider data handling, payment configuration and spending limits before enabling either service.
- [ ] Document rollback, incident response and monitoring without logging resume contents or secrets.

Use a separate staging database and synthetic data. Never commit API keys or candidate files. Do not assume local SQLite is suitable for multi-host deployment.

# Local PostgreSQL backup monitoring

Backups remain in the private host directory (0700; dump files 0600).
After archive validation, the host backup records a timestamp and low-disk
status in the existing PostgreSQL operational-events table. Alert containers
fall back to that receipt when they cannot read the host backup directory.
They do not need read access to sensitive database dumps. A missing or stale
receipt still alerts. This measures backup creation/validation, not independent
ongoing existence of a dump after the host writes a receipt.

The Mac installer schedules the existing PostgreSQL dump command every six
hours while the user session and Docker are available. The established
30-day retention policy is unchanged. The initial run verifies a disposable
restore; scheduled runs validate the archive listing. Full coordinated
PostgreSQL/object-storage backups and off-host disaster recovery must also
be configured on the deployment server; this local schedule is not a
substitute for them.

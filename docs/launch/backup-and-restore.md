# Backup and restore

Recoverability requires both database records and the original files they
reference. A database-only backup cannot restore missing resume bytes.
Create coordinated database, local storage and private object-storage
backups under a controlled write boundary.

## Recovery acceptance

- Restrict backup access and verify successful archive creation.
- Record the recovery point and integrity checks without logging content.
- Restore into isolated database and storage destinations.
- Verify schema, critical record counts, credit balances and referenced
  file size/digest.
- Verify that the restored application can read and delete synthetic files.
- Ensure that cleanup affects only the disposable restore environment.

Monitor backup health and age. See
[backup host monitoring](../backup-host-monitoring.md) for the existing
monitoring approach. A timestamp or checksum alone does not establish
recoverability; an isolated restore exercise is the evidence.

Keep backup archives, recovery keys and private receipts outside Git.
Use retention and off-host backup policies appropriate to the data and
business; do not retain customer originals indefinitely by default.

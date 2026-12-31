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

## Verified private preview recovery

The controlled exercise paused preview write services, captured a logical
PostgreSQL dump and role definitions without role passwords, and archived
both private object storage and the local application data volume. A
manifest recorded SHA-256 checksums. Services were restarted before
archive encryption.

The encrypted archive was copied off the server and its checksum matched.
A separate Docker network with disposable PostgreSQL and object-storage
instances restored the snapshot without modifying live data. The check
confirmed 37 application tables and one synthetic original PDF with the
expected byte count and digest. The live API was healthy afterward.

This establishes recoverability of that preview snapshot, not a guaranteed
recovery time for future customer workloads. A deletion test on restored
data, full private runtime configuration recovery, retention rules and
production worker-aware scheduling remain open. See
[automated backups](automated-backups.md) for the current scheduler boundary.

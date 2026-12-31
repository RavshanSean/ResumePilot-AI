# Private object storage

The storage implementation supports local and S3-compatible destinations.
Temporary inputs and saved originals use separate object namespaces.
Database metadata identifies the owner and storage location, allowing
mixed-backend reads during transitions.

The intended operational boundary is a private authenticated object service
reached through the restricted storage gateway. Do not publish the object
service or its administration interface on the internet.

## Lifecycle and recovery

- Verify upload and read integrity using the recorded size and digest.
- Keep write intents and deletion queues recoverable across failures.
- Check that expiry and user-requested deletion actually finish.
- Investigate orphan candidates through recovery tooling; do not convert
  a one-time inventory discrepancy into an immediate destructive sweep.
- Monitor pending deletions, recovery work and capacity before admitting
  additional files.

Storage migrations are in [infrastructure/storage](../../infrastructure/storage/).
See the storage compose overlays for runtime wiring. Database metadata and
file backups must be restored as a coordinated set, not as independently
selected snapshots.

## Private preview acceptance

Private object storage and its maintenance service are deployed. The
synthetic workflow verified candidate folder movement, evidence retrieval
and original resume download. The recovery exercise restored an original
PDF from the coordinated object-storage archive and compared its recorded
length and SHA-256 digest against restored database metadata.

This exercise validates the tested object, not all future objects or
storage capacity. Keep both temporary and saved object namespaces private,
monitor deletion and orphan recovery, and re-run restoration after
material changes to storage format or configuration.

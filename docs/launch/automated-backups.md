# Automated encrypted preview backups

## Data and key boundaries

A scheduled backup must contain a consistent database snapshot, role
definitions without passwords, the local application data volume and
private object-storage data. Hash the components before encryption.
Keep the encrypted archive and checksum evidence outside Git.

Use public-key encryption for unattended operation. The backup host
receives only the encryption public key; the private recovery key stays
off the server and is protected by a passphrase. Validate the recipient
fingerprint out of band. Restrict archive access, account for available
disk capacity and preserve access to prior recovery keys when rotating
the recipient.

## Verified preview automation

A daily server timer encrypts a coordinated snapshot using the
public key. Its initial run completed successfully, and the encrypted
archive was manually copied to a separate machine. Decryption with the
off-server private key and all component checksum checks passed.

The current timer only runs while continuous paid processing is disabled
and no nonterminal analysis jobs are present. It briefly pauses preview
writers to obtain the storage snapshot, then resumes them. It is not
yet suitable for running unattended alongside active production workers.

## Remaining operational acceptance

- Adapt the backup write boundary to safely drain production workers and
  admit no new jobs during a planned maintenance window.
- Configure off-host transfer, retention and disk-capacity safeguards.
- Securely preserve a second usable copy of the recovery key; never
  publish it or put it on the backup server.
- Verify backup-failure notifications and recovery-key rotation.
- Periodically perform a full isolated restore; checksum validation
  alone is not equivalent to restoration.
- Keep private runtime configuration recovery separate from the data
  archive and verify it without exposing secrets.

See [backup and restore](backup-and-restore.md) and
[operational monitoring](../backup-host-monitoring.md).

## Daily backup monitoring

The VPS administration service reads a separate backup metadata receipt.
Daily archive freshness uses a 26-hour threshold. Archive contents and
recovery keys are not mounted into the admin service. Deployment and
notification delivery acceptance remain required.

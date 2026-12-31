# Production storage release gate

Do not use real resumes until encryption is independently verified on the selected host.

- Provision encrypted volumes covering the database, SQLite sidecars and temporary uploads.
- Use a dedicated non-root service account, private directories (0700), and umask 077 before starting processes.
- Encrypt backups separately and test restoration; restrict access to encryption keys.
- Verify mount configuration and encryption with the hosting provider or operating system.
- Keep keys outside the repository and backups of application data.
- Run `python -m app.storage_security` from backend as the service account.
- Run the existing production configuration preflight separately.
- Permission checks do not prove encryption, protect against a compromised running service, or migrate existing plaintext data.
- Before migration, stop workers and uploaders, verify backups, and plan secure disposal of old plaintext copies.

## Evidence and limits

The deployed preview has a restricted object gateway, a private database
network, and an encrypted coordinated recovery archive. An isolated
restore verified access to a synthetic PDF and its integrity digest.

Archive encryption protects the archive, not the live database or object
volume. Encryption at rest for active volumes, recovery-key custody,
backup retention and a full production deletion review remain separate
release checks. Do not mark them complete solely because the encrypted
backup was created and restored.

-- Apply only after 001_storage_lifecycle.sql and 002_deletion_trigger.sql.
-- Existing jobs remain unclaimed. Safe to run repeatedly on PostgreSQL.
BEGIN;
SET LOCAL search_path TO migration_rehearsal, pg_catalog;
ALTER TABLE storage_deletion_queue ADD COLUMN IF NOT EXISTS claim_token TEXT;
ALTER TABLE storage_deletion_queue ADD COLUMN IF NOT EXISTS lease_until BIGINT;
CREATE INDEX IF NOT EXISTS storage_deletion_claim_idx
    ON storage_deletion_queue(next_attempt_at, lease_until);
COMMIT;

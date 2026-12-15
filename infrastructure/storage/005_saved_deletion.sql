BEGIN;

SET LOCAL search_path TO migration_rehearsal, pg_catalog;

CREATE TABLE IF NOT EXISTS saved_storage_deletions (
    file_id TEXT PRIMARY KEY,
    created_at BIGINT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0
        CHECK (attempts >= 0),
    next_attempt_at BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS saved_storage_retry_idx
ON saved_storage_deletions(next_attempt_at);

CREATE OR REPLACE FUNCTION
migration_rehearsal.queue_saved_storage_deletion()
RETURNS trigger
LANGUAGE plpgsql
SET search_path TO migration_rehearsal, pg_catalog
AS $$
BEGIN
    IF OLD.storage_backend = 's3' THEN
        INSERT INTO saved_storage_deletions (
            file_id, created_at, next_attempt_at
        )
        VALUES (
            OLD.file_id,
            EXTRACT(EPOCH FROM CURRENT_TIMESTAMP)::BIGINT,
            EXTRACT(EPOCH FROM CURRENT_TIMESTAMP)::BIGINT
        )
        ON CONFLICT (file_id) DO NOTHING;
    END IF;

    RETURN OLD;
END;
$$;

DROP TRIGGER IF EXISTS queue_saved_storage_deletion
ON saved_resumes;

CREATE TRIGGER queue_saved_storage_deletion
AFTER DELETE ON saved_resumes
FOR EACH ROW
EXECUTE FUNCTION
migration_rehearsal.queue_saved_storage_deletion();

COMMIT;

BEGIN;

SET LOCAL search_path TO migration_rehearsal, pg_catalog;

ALTER TABLE temporary_resume_files
ADD COLUMN IF NOT EXISTS storage_backend TEXT
NOT NULL DEFAULT 'local'
CHECK (storage_backend IN ('local', 's3'));

CREATE TABLE IF NOT EXISTS storage_deletion_queue (
    file_id TEXT PRIMARY KEY,
    storage_backend TEXT NOT NULL
        CHECK (storage_backend IN ('local', 's3')),
    created_at BIGINT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0
        CHECK (attempts >= 0),
    next_attempt_at BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS storage_deletion_retry_idx
ON storage_deletion_queue(next_attempt_at);

CREATE INDEX IF NOT EXISTS temporary_storage_owner_idx
ON temporary_resume_files(user_id);

COMMIT;

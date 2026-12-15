BEGIN;

SET LOCAL search_path TO migration_rehearsal, pg_catalog;

ALTER TABLE saved_resumes
ADD COLUMN IF NOT EXISTS storage_backend TEXT
NOT NULL DEFAULT 'database'
CHECK (storage_backend IN ('database', 's3'));

CREATE INDEX IF NOT EXISTS saved_storage_backend_idx
ON saved_resumes(storage_backend);

COMMIT;

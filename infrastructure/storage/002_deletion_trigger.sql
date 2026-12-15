BEGIN;

SET LOCAL search_path TO migration_rehearsal, pg_catalog;

CREATE OR REPLACE FUNCTION migration_rehearsal.queue_storage_deletion()
RETURNS trigger
LANGUAGE plpgsql
SET search_path TO migration_rehearsal, pg_catalog
AS $$
BEGIN
    INSERT INTO storage_deletion_queue (
        file_id,
        storage_backend,
        created_at,
        attempts,
        next_attempt_at
    )
    VALUES (
        OLD.file_id,
        OLD.storage_backend,
        EXTRACT(EPOCH FROM CURRENT_TIMESTAMP)::BIGINT,
        0,
        EXTRACT(EPOCH FROM CURRENT_TIMESTAMP)::BIGINT
    )
    ON CONFLICT (file_id) DO NOTHING;

    RETURN OLD;
END;
$$;

DROP TRIGGER IF EXISTS queue_temporary_storage_deletion
ON temporary_resume_files;

CREATE TRIGGER queue_temporary_storage_deletion
AFTER DELETE ON temporary_resume_files
FOR EACH ROW
EXECUTE FUNCTION migration_rehearsal.queue_storage_deletion();

COMMIT;

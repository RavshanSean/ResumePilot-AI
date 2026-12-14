BEGIN;

SET LOCAL search_path TO migration_rehearsal, pg_catalog;
SET LOCAL lock_timeout = '10s';

CREATE OR REPLACE FUNCTION migration_rehearsal.remember_original_deletion()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = migration_rehearsal, pg_catalog
AS $$
BEGIN
    INSERT INTO deleted_job_originals
        (user_id, request_id, position)
    SELECT user_id, request_id, position
    FROM saved_job_originals
    WHERE file_id = OLD.file_id
    ON CONFLICT DO NOTHING;

    RETURN OLD;
END;
$$;

DROP TRIGGER IF EXISTS remember_original_deletion
ON saved_resumes;

CREATE TRIGGER remember_original_deletion
BEFORE DELETE ON saved_resumes
FOR EACH ROW
EXECUTE FUNCTION migration_rehearsal.remember_original_deletion();

COMMIT;

BEGIN;

SET LOCAL search_path TO migration_rehearsal, pg_catalog;

CREATE TABLE IF NOT EXISTS storage_write_intents (
    file_id TEXT NOT NULL,
    namespace TEXT NOT NULL
        CHECK(namespace IN ('temporary','saved')),
    byte_count BIGINT NOT NULL CHECK(byte_count > 0),
    created_at BIGINT NOT NULL,
    PRIMARY KEY(namespace,file_id)
);

CREATE INDEX IF NOT EXISTS storage_intent_age_idx
ON storage_write_intents(created_at);

CREATE INDEX IF NOT EXISTS saved_storage_owner_digest_idx
ON saved_resumes(user_id,sha256,byte_count);

COMMIT;

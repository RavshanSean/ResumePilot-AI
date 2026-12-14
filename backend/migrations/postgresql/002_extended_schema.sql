BEGIN;

SET LOCAL search_path TO migration_rehearsal, pg_catalog;
SET LOCAL lock_timeout = '10s';
SET LOCAL statement_timeout = '60s';

CREATE TABLE IF NOT EXISTS bulk_upload_sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    sizes_json TEXT NOT NULL,
    created_at BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS bulk_sessions_owner
ON bulk_upload_sessions(user_id);

CREATE TABLE IF NOT EXISTS bulk_chunk_manifests (
    session_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    PRIMARY KEY(session_id, chunk_index),
    FOREIGN KEY(session_id)
        REFERENCES bulk_upload_sessions(session_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS bulk_stored_files (
    session_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    file_id TEXT NOT NULL UNIQUE,
    PRIMARY KEY(session_id, position),
    FOREIGN KEY(session_id)
        REFERENCES bulk_upload_sessions(session_id)
        ON DELETE CASCADE,
    FOREIGN KEY(file_id)
        REFERENCES temporary_resume_files(file_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS saved_resumes (
    file_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    data BYTEA NOT NULL,
    sha256 TEXT NOT NULL,
    byte_count INTEGER NOT NULL,
    created_at BIGINT NOT NULL,
    FOREIGN KEY(user_id)
        REFERENCES users(id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS saved_resumes_owner
ON saved_resumes(user_id, file_id);

CREATE TABLE IF NOT EXISTS saved_job_originals (
    user_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    file_id TEXT NOT NULL UNIQUE,
    PRIMARY KEY(user_id, request_id, position),
    FOREIGN KEY(user_id, request_id)
        REFERENCES analysis_batches(user_id, request_id)
        ON DELETE CASCADE,
    FOREIGN KEY(file_id)
        REFERENCES saved_resumes(file_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS deleted_job_originals (
    user_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    PRIMARY KEY(user_id, request_id, position),
    FOREIGN KEY(user_id, request_id)
        REFERENCES analysis_batches(user_id, request_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS paid_ai_reservations (
    day TEXT PRIMARY KEY,
    reserved_microusd BIGINT NOT NULL
);

ALTER TABLE paid_ai_reservations
ALTER COLUMN reserved_microusd TYPE BIGINT;

CREATE TABLE IF NOT EXISTS provider_daily_attempts (
    day TEXT PRIMARY KEY,
    attempts INTEGER NOT NULL CHECK(attempts >= 0)
);

CREATE TABLE IF NOT EXISTS recovery_checkpoint (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    cursor_json TEXT NOT NULL
);

GRANT USAGE ON SCHEMA migration_rehearsal
TO resumepilot_app;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA migration_rehearsal
TO resumepilot_app;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA migration_rehearsal
TO resumepilot_app;

COMMIT;

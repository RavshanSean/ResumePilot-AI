from unittest.mock import Mock

from app import saved_resumes
from app import persistent_objects
from app import saved_deletion_worker
from app.auth import connection
from test_async_failure_recovery import environment


def test_persistent_s3_lifecycle(environment, monkeypatch):
    _, uid, _, _ = environment

    monkeypatch.setenv(
        "RESUMEPILOT_ENABLE_SAVED_RESUMES", "1"
    )

    monkeypatch.setenv(
        "RESUMEPILOT_SAVED_STORAGE_BACKEND", "database"
    )

    old_id = saved_resumes.save_resume(
        uid, "old.pdf", b"database original"
    )

    with connection() as db:
        db.execute("""
            ALTER TABLE saved_resumes
            ADD COLUMN storage_backend TEXT
            NOT NULL DEFAULT 'database'
        """)

        db.execute("""
            CREATE TABLE saved_storage_deletions (
                file_id TEXT PRIMARY KEY,
                created_at INTEGER NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at INTEGER NOT NULL
            )
        """)

        db.execute("""
            CREATE TRIGGER test_saved_deletion
            AFTER DELETE ON saved_resumes
            WHEN OLD.storage_backend='s3'
            BEGIN
                INSERT INTO saved_storage_deletions
                (file_id,created_at,next_attempt_at)
                VALUES (OLD.file_id,0,0);
            END
        """)

    import hashlib

    objects = {}

    def put(fid, data):
        objects[fid] = data
        return hashlib.sha256(data).hexdigest()

    def read(fid, size, digest):
        data = objects[fid]
        assert len(data) == size
        assert hashlib.sha256(data).hexdigest() == digest
        return data

    monkeypatch.setattr(
        persistent_objects, "put_original", put
    )

    monkeypatch.setattr(
        persistent_objects, "read_original", read
    )

    monkeypatch.setenv(
        "RESUMEPILOT_SAVED_STORAGE_BACKEND", "s3"
    )

    fid = saved_resumes.save_resume(
        uid, "new.pdf", b"s3 original"
    )

    assert saved_resumes.read_saved_resume(
        uid, fid
    )[1] == b"s3 original"

    assert saved_resumes.read_saved_resume(
        uid, old_id
    )[1] == b"database original"

    assert not saved_resumes.delete_saved_resume(
        "wrong-owner", fid
    )

    assert saved_resumes.delete_saved_resume(uid, fid)

    failing = Mock(side_effect=OSError("Unavailable"))

    monkeypatch.setattr(
        saved_deletion_worker,
        "delete_original",
        failing
    )

    result = saved_deletion_worker.process_saved_deletions(
        now=100
    )

    assert result["retried"] == 1
    assert fid in objects

    monkeypatch.setattr(
        saved_deletion_worker,
        "delete_original",
        lambda key: objects.pop(key, None)
    )

    result = saved_deletion_worker.process_saved_deletions(
        now=200
    )

    assert result["deleted"] == 1
    assert fid not in objects

"""Persistent S3 write intent coverage, entirely offline with mocked S3."""
import hashlib

import pytest

from app import saved_resumes as saved
from app import original_sync as sync
from app import persistent_objects
from app.auth import connection
from test_async_failure_recovery import environment


def configure(environment, monkeypatch):
    _, uid, _, _ = environment
    monkeypatch.setenv("RESUMEPILOT_ENABLE_SAVED_RESUMES", "1")
    monkeypatch.setenv("RESUMEPILOT_SAVED_STORAGE_BACKEND", "database")
    saved.enabled()
    with connection() as db:
        db.execute("ALTER TABLE saved_resumes ADD COLUMN storage_backend TEXT NOT NULL DEFAULT 'database'")
        db.execute("""CREATE TABLE storage_write_intents (
            file_id TEXT NOT NULL, namespace TEXT NOT NULL,
            byte_count INTEGER NOT NULL, created_at INTEGER NOT NULL,
            PRIMARY KEY(namespace,file_id))""")
    monkeypatch.setenv("RESUMEPILOT_SAVED_STORAGE_BACKEND", "s3")
    monkeypatch.setattr(saved, "_postgres_runtime", lambda: True)
    monkeypatch.setattr(sync, "_postgres_runtime", lambda: True)
    objects = {}

    def put(fid, data):
        objects[fid] = data
        return hashlib.sha256(data).hexdigest()

    monkeypatch.setattr(persistent_objects, "put_original", put)
    monkeypatch.setattr(persistent_objects, "read_original", lambda fid, size, sha: objects[fid])
    return uid, objects


def intents():
    with connection() as db:
        return db.execute("SELECT file_id,namespace FROM storage_write_intents").fetchall()


def test_manual_save_commits_metadata_and_clears_intent(environment, monkeypatch):
    uid, objects = configure(environment, monkeypatch)
    fid = saved.save_resume(uid, "resume.pdf", b"synthetic-saved")
    assert objects[fid] == b"synthetic-saved"
    assert saved.read_saved_resume(uid, fid) == ("resume.pdf", b"synthetic-saved")
    assert intents() == []


def test_failed_metadata_keeps_durable_intent(environment, monkeypatch):
    uid, objects = configure(environment, monkeypatch)
    def fail(*args, **kwargs):
        raise RuntimeError("Synthetic DB failure after upload")
    monkeypatch.setattr(saved, "insert_saved_original", fail)
    with pytest.raises(RuntimeError, match="Synthetic DB failure"):
        saved.save_resume(uid, "resume.pdf", b"synthetic-saved")
    assert len(objects) == 1
    assert len(intents()) == 1
    assert intents()[0][1] == "saved"
    with connection() as db:
        assert db.execute("SELECT COUNT(*) FROM saved_resumes").fetchone()[0] == 0


def test_upload_exception_retains_intent(environment, monkeypatch):
    uid, _ = configure(environment, monkeypatch)
    def fail(fid, data):
        raise OSError("Synthetic network failure")
    monkeypatch.setattr(persistent_objects, "put_original", fail)
    with pytest.raises(OSError, match="Synthetic network failure"):
        saved.save_resume(uid, "resume.pdf", b"synthetic-saved")
    assert len(intents()) == 1


def test_unprepared_write_rejected(environment, monkeypatch):
    uid, _ = configure(environment, monkeypatch)
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        with pytest.raises(RuntimeError, match="must be staged"):
            saved.insert_saved_original(db, "a" * 48, uid, "resume.pdf", b"data")


def test_completed_job_archival_stages_outside_transaction(environment, monkeypatch):
    uid, objects = configure(environment, monkeypatch)
    from app.batch_journal import claim_and_reserve, fingerprint_batch, complete_batch
    from app.job_queue import stage_job_inputs
    with connection() as db:
        db.execute("""CREATE TABLE saved_job_originals (
            user_id TEXT NOT NULL, request_id TEXT NOT NULL,
            position INTEGER NOT NULL, file_id TEXT NOT NULL UNIQUE,
            PRIMARY KEY(user_id,request_id,position))""")
        db.execute("""CREATE TABLE deleted_job_originals (
            user_id TEXT NOT NULL, request_id TEXT NOT NULL,
            position INTEGER NOT NULL,
            PRIMARY KEY(user_id,request_id,position))""")
    uploads = [("resume.pdf", b"synthetic-original")]
    claim_and_reserve(uid, "s3-archive", fingerprint_batch("Python", uploads), 1)
    stage_job_inputs(uid, "s3-archive", "Python", uploads)
    complete_batch(uid, "s3-archive", [{"evidence": []}])
    assert sync.sync_originals(uid, "s3-archive") == 1
    assert sync.sync_originals(uid, "s3-archive") == 0
    assert len(objects) == 1
    assert intents() == []

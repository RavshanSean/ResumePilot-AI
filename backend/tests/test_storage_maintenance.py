from unittest.mock import Mock

import pytest

from app import storage_maintenance as maintenance
from app import temporary_storage as storage
from app.auth import connection
from test_async_failure_recovery import environment


@pytest.fixture
def lifecycle(environment, monkeypatch):
    monkeypatch.setenv("RESUMEPILOT_STORAGE_LIFECYCLE", "1")

    with connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS storage_deletion_queue (
                file_id TEXT PRIMARY KEY,
                storage_backend TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at INTEGER NOT NULL,
                claim_token TEXT,
                lease_until INTEGER
            )
        """)

        db.execute("""
            CREATE TRIGGER IF NOT EXISTS test_storage_deletion
            AFTER DELETE ON temporary_resume_files
            BEGIN
                INSERT OR IGNORE INTO storage_deletion_queue
                (file_id,storage_backend,created_at,next_attempt_at)
                VALUES (
                    OLD.file_id,
                    OLD.storage_backend,
                    0,
                    0
                );
            END
        """)

    return environment


def test_durable_local_delete(lifecycle):
    _, uid, _, _ = lifecycle

    fid = storage.store_resume(uid, "a.pdf", b"synthetic")
    target = storage.storage_root() / (fid + ".upload")

    assert target.exists()
    assert storage.delete_resume("wrong-owner", fid) is False
    assert storage.delete_resume(uid, fid) is True

    assert target.exists()

    result = maintenance.run_once()

    assert result["deleted"] == 1
    assert not target.exists()


def test_mixed_expiry(lifecycle, monkeypatch):
    _, uid, _, _ = lifecycle

    monkeypatch.setenv("RESUMEPILOT_TEMP_STORAGE_BACKEND", "local")

    local_id = storage.store_resume(
        uid, "local.pdf", b"local", ttl_seconds=1, now=100
    )

    service = Mock()

    monkeypatch.setattr(storage, "_s3", lambda: service)
    monkeypatch.setenv("RESUMEPILOT_TEMP_STORAGE_BACKEND", "s3")

    remote_id = storage.store_resume(
        uid, "remote.pdf", b"remote", ttl_seconds=1, now=100
    )

    assert storage.cleanup_expired(now=102) == 2

    with connection() as db:
        rows = db.execute("""
            SELECT file_id,storage_backend
            FROM storage_deletion_queue
        """).fetchall()

    locations = {
        row["file_id"]: row["storage_backend"]
        for row in rows
    }

    assert locations[local_id] == "local"
    assert locations[remote_id] == "s3"


def test_maintenance_disabled(monkeypatch):
    monkeypatch.delenv(
        "RESUMEPILOT_STORAGE_LIFECYCLE",
        raising=False
    )

    with pytest.raises(RuntimeError):
        maintenance.run_once()


from unittest.mock import Mock
from app import storage_maintenance as maintenance

def test_maintenance_cycle(monkeypatch):
    monkeypatch.setenv("RESUMEPILOT_STORAGE_LIFECYCLE", "1")
    expired = Mock(return_value=5)
    temporary = Mock(return_value={"deleted": 3})
    saved = Mock(return_value={"deleted": 2})
    recovery = Mock(return_value={"stale_writes": 0})

    monkeypatch.setattr(
        maintenance, "cleanup_expired", expired
    )

    monkeypatch.setattr(
        maintenance, "process_deletions", temporary
    )

    monkeypatch.setattr(
        maintenance, "process_saved_deletions", saved
    )

    monkeypatch.setattr(
        maintenance, "recovery_report", recovery
    )

    result = maintenance.maintenance_cycle()

    assert result["expired"] == 5
    assert result["temporary_deletions"]["deleted"] == 3
    assert result["saved_deletions"]["deleted"] == 2
    assert result["recovery"]["stale_writes"] == 0

    expired.assert_called_once_with(limit=100)
    temporary.assert_called_once_with(limit=10)
    saved.assert_called_once_with(limit=10)


def test_extended_maintenance_disabled(monkeypatch):
    monkeypatch.delenv("RESUMEPILOT_STORAGE_LIFECYCLE", raising=False)
    with pytest.raises(RuntimeError):
        maintenance.maintenance_cycle()

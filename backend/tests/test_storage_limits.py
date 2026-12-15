import pytest

from app import temporary_storage as storage
from app.storage_limits import positive_limit
from test_async_failure_recovery import environment


def test_account_byte_quota(environment, monkeypatch):
    _, uid, _, _ = environment
    monkeypatch.setenv("RESUMEPILOT_TEMP_USER_BYTES", "5")

    fid = storage.store_resume(uid, "a.pdf", b"12345")

    with pytest.raises(ValueError, match="Account storage quota"):
        storage.store_resume(uid, "b.pdf", b"1")

    assert storage.read_resume(uid, fid)[1] == b"12345"


def test_file_count_quota(environment, monkeypatch):
    _, uid, _, _ = environment
    monkeypatch.setenv("RESUMEPILOT_TEMP_USER_FILES", "1")

    storage.store_resume(uid, "a.pdf", b"123")

    with pytest.raises(ValueError, match="Temporary file quota"):
        storage.store_resume(uid, "b.pdf", b"123")


def test_global_byte_quota(environment, monkeypatch):
    _, uid, _, _ = environment
    monkeypatch.setenv("RESUMEPILOT_TEMP_GLOBAL_BYTES", "3")

    storage.store_resume(uid, "a.pdf", b"123")

    with pytest.raises(ValueError, match="Application storage quota"):
        storage.store_resume(uid, "b.pdf", b"1")


def test_quota_released_after_deletion(environment, monkeypatch):
    _, uid, _, _ = environment
    monkeypatch.setenv("RESUMEPILOT_TEMP_USER_FILES", "1")

    fid = storage.store_resume(uid, "a.pdf", b"123")
    assert storage.delete_resume(uid, fid)

    assert storage.store_resume(uid, "b.pdf", b"456")


@pytest.mark.parametrize("value", ["0", "-1", "invalid", "1.5"])
def test_invalid_limit(monkeypatch, value):
    monkeypatch.setenv("TEST_STORAGE_LIMIT", value)

    with pytest.raises(RuntimeError):
        positive_limit("TEST_STORAGE_LIMIT", 100)

import pytest

from app.saved_resumes import saved_storage_backend


def test_saved_storage_default(monkeypatch):
    monkeypatch.delenv(
        "RESUMEPILOT_SAVED_STORAGE_BACKEND",
        raising=False
    )

    assert saved_storage_backend() == "database"


def test_saved_storage_invalid(monkeypatch):
    monkeypatch.setenv(
        "RESUMEPILOT_SAVED_STORAGE_BACKEND",
        "invalid"
    )

    with pytest.raises(RuntimeError):
        saved_storage_backend()


def test_saved_storage_s3_configuration(monkeypatch):
    monkeypatch.setenv(
        "RESUMEPILOT_SAVED_STORAGE_BACKEND",
        "s3"
    )

    assert saved_storage_backend() == "s3"

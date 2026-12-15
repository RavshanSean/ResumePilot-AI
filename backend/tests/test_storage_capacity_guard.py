from types import SimpleNamespace

import pytest

from app import storage_capacity_guard as guard


def test_capacity_available(monkeypatch):
    monkeypatch.setenv(
        "RESUMEPILOT_STORAGE_MIN_FREE_BYTES", "100"
    )

    monkeypatch.setattr(guard, "storage_root", lambda: "/")
    monkeypatch.setattr(
        guard.shutil,
        "disk_usage",
        lambda path: SimpleNamespace(free=1000)
    )

    guard.enforce_local_capacity(100)


def test_capacity_exhausted(monkeypatch):
    monkeypatch.setenv(
        "RESUMEPILOT_STORAGE_MIN_FREE_BYTES", "100"
    )

    monkeypatch.setattr(guard, "storage_root", lambda: "/")
    monkeypatch.setattr(
        guard.shutil,
        "disk_usage",
        lambda path: SimpleNamespace(free=150)
    )

    with pytest.raises(OSError):
        guard.enforce_local_capacity(100)

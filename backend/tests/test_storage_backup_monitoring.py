import importlib.util
import os
import time
from pathlib import Path

import pytest


@pytest.fixture
def monitor():
    path = Path("/monitor/admin_alert_worker.py")
    spec = importlib.util.spec_from_file_location(
        "storage_monitor", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_missing_backup_directory(monitor, monkeypatch, tmp_path):
    monkeypatch.setenv(
        "RESUMEPILOT_POSTGRES_BACKUP_DIR",
        str(tmp_path / "missing")
    )

    assert "PostgreSQL backup monitoring unavailable" in (
        monitor.postgres_backup_signals(time.time())
    )


def test_missing_backup(monitor, monkeypatch, tmp_path):
    monkeypatch.setenv(
        "RESUMEPILOT_POSTGRES_BACKUP_DIR", str(tmp_path)
    )

    assert "No recent PostgreSQL backup within seven hours" in (
        monitor.postgres_backup_signals(time.time())
    )


def test_fresh_backup(monitor, monkeypatch, tmp_path):
    monkeypatch.setenv(
        "RESUMEPILOT_POSTGRES_BACKUP_DIR", str(tmp_path)
    )

    (tmp_path / "cutover-test.dump").write_bytes(b"test")

    assert "No recent PostgreSQL backup within seven hours" not in (
        monitor.postgres_backup_signals(time.time())
    )


def test_stale_backup(monitor, monkeypatch, tmp_path):
    monkeypatch.setenv(
        "RESUMEPILOT_POSTGRES_BACKUP_DIR", str(tmp_path)
    )

    path = tmp_path / "cutover-test.dump"
    path.write_bytes(b"test")

    old = time.time() - 8 * 3600
    os.utime(path, (old, old))

    assert "No recent PostgreSQL backup within seven hours" in (
        monitor.postgres_backup_signals(time.time())
    )


def test_empty_backup(monitor, monkeypatch, tmp_path):
    monkeypatch.setenv(
        "RESUMEPILOT_POSTGRES_BACKUP_DIR", str(tmp_path)
    )

    (tmp_path / "cutover-empty.dump").touch()

    assert "No recent PostgreSQL backup within seven hours" in (
        monitor.postgres_backup_signals(time.time())
    )

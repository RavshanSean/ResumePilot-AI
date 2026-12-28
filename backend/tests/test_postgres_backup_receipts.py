"""Backup monitoring without granting the alert container access to dumps."""
import contextlib
import importlib.util
from pathlib import Path
import pytest
from app import postgres_adapter

path = Path('/monitor/admin_alert_worker.py')
if not path.exists():
    path = Path(__file__).resolve().parents[2] / 'admin_alert_worker.py'
spec = importlib.util.spec_from_file_location('backup_monitor_test_module', path)
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)


@pytest.mark.parametrize('row,expected', [
    ((100000, 'verified'), []),
    ((100000, 'verified_low_disk'), ['Backup disk free space below 15%']),
    ((70000, 'verified'), ['No recent PostgreSQL backup within seven hours']),
    ((101000, 'verified'), ['PostgreSQL backup timestamp invalid']),
    (None, ['No recent PostgreSQL backup within seven hours']),
])
def test_private_backup_receipts(monkeypatch, tmp_path, row, expected):
    class DB:
        def execute(self, query):
            assert "kind='postgres_backup'" in query
            return self
        def fetchone(self):
            return row
    @contextlib.contextmanager
    def connect(*, write):
        assert write is False
        yield DB()
    monkeypatch.setattr(postgres_adapter, 'connection', connect)
    monkeypatch.setenv('RESUMEPILOT_DATABASE_ENGINE','postgres-rehearsal')
    monkeypatch.setenv('RESUMEPILOT_POSTGRES_BACKUP_DIR', str(tmp_path / 'not-mounted'))
    assert monitor.postgres_backup_signals(100000) == expected


def test_missing_database_receipt_fails_closed(monkeypatch, tmp_path):
    def fail(**kw):
        raise RuntimeError('mock database unavailable')
    monkeypatch.setattr(postgres_adapter,'connection',fail)
    monkeypatch.setenv('RESUMEPILOT_DATABASE_ENGINE','postgres-rehearsal')
    monkeypatch.setenv('RESUMEPILOT_POSTGRES_BACKUP_DIR', str(tmp_path / 'private-not-mounted'))
    assert monitor.postgres_backup_signals(100000) == ['PostgreSQL backup monitoring unavailable']

import pytest
from app import bulk_scheduler as scheduler


def test_disabled(monkeypatch):
    monkeypatch.delenv('RESUMEPILOT_ENABLE_BULK_SCHEDULER', raising=False)
    with pytest.raises(RuntimeError, match='disabled'):
        scheduler.schedule_bulk('u', 's', 'Python')


def test_empty_iterator(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_BULK_SCHEDULER', '1')
    monkeypatch.setattr(scheduler, 'iter_analysis_chunks', lambda *args: iter(()))
    assert scheduler.schedule_bulk('u', 's', 'Python') == []

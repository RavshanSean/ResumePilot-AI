import pytest
from app import recovery_cli


def test_disabled(monkeypatch):
    monkeypatch.delenv('RESUMEPILOT_ENABLE_RECOVERY_SWEEP', raising=False)
    with pytest.raises(RuntimeError):
        recovery_cli.run_sweep()


def test_bounded_sweep(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_RECOVERY_SWEEP', '1')
    calls = []
    def page(*, limit, after):
        calls.append((limit, after))
        return {'succeeded': 2, 'failed': 1, 'next_cursor': ['u', str(len(calls))]}
    monkeypatch.setattr(recovery_cli, 'recover_page', page)
    totals, cursor = recovery_cli.run_sweep(max_pages=2, limit=3)
    assert calls == [(3, None), (3, ['u', '1'])]
    assert totals == {'pages': 2, 'succeeded': 4, 'failed': 2, 'more': True}
    assert cursor == ['u', '2']


def test_finished_sweep(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_RECOVERY_SWEEP', '1')
    monkeypatch.setattr(recovery_cli, 'recover_page', lambda **kw: {'succeeded': 1, 'failed': 0, 'next_cursor': None})
    totals, cursor = recovery_cli.run_sweep()
    assert totals == {'pages': 1, 'succeeded': 1, 'failed': 0, 'more': False}
    assert cursor is None
    with pytest.raises(ValueError):
        recovery_cli.run_sweep(max_pages=101)

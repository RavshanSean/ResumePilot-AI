import pytest
from app import worker_cli


def test_confirmation_required(monkeypatch):
    monkeypatch.setattr(worker_cli, 'run_worker', lambda **kw: pytest.fail('Unexpected worker'))
    with pytest.raises(SystemExit) as exc:
        worker_cli.main([])
    assert exc.value.code == 2


def test_bounded_execution(monkeypatch):
    def run(**kw):
        assert kw['max_jobs'] == 3
        assert kw['max_idle'] == 2
        return 3
    monkeypatch.setattr(worker_cli, 'run_worker', run)
    assert worker_cli.main(['--confirm-live', '--max-jobs', '3', '--max-idle', '2']) == 0


def test_failure_does_not_retry(monkeypatch):
    calls = []
    def run(**kw):
        calls.append(1)
        raise RuntimeError('synthetic failure')
    monkeypatch.setattr(worker_cli, 'run_worker', run)
    assert worker_cli.main(['--confirm-live']) == 1
    assert calls == [1]

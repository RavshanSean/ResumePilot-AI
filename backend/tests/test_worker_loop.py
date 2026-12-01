import pytest
from app.worker_loop import run_worker


@pytest.fixture
def enabled(monkeypatch):
    for flag in ('RESUMEPILOT_ENABLE_WORKER_LOOP', 'RESUMEPILOT_ENABLE_AI_WORKER', 'RESUMEPILOT_ENABLE_OPENAI'):
        monkeypatch.setenv(flag, '1')
    monkeypatch.setenv('OPENAI_API_KEY', 'mock-key')
    monkeypatch.setenv('RESUMEPILOT_OPENAI_MODEL', 'mock-model')


def test_disabled(monkeypatch):
    monkeypatch.delenv('RESUMEPILOT_ENABLE_WORKER_LOOP', raising=False)
    with pytest.raises(RuntimeError, match='disabled'):
        run_worker(process=lambda: pytest.fail('Unexpected processing'))


def test_bounded_jobs(enabled):
    calls = []
    def process():
        calls.append(1)
        return True
    assert run_worker(max_jobs=3, process=process) == 3
    assert len(calls) == 3


def test_idle_limit(enabled):
    sleeps = []
    assert run_worker(max_idle=3, process=lambda: False, sleep=sleeps.append) == 0
    assert sleeps == [2, 2]


def test_no_retry_on_failure(enabled):
    calls = []
    def process():
        calls.append(1)
        raise RuntimeError('failure')
    with pytest.raises(RuntimeError, match='failure'):
        run_worker(max_jobs=3, process=process)
    assert calls == [1]

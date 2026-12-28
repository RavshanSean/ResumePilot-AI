from concurrent.futures import ThreadPoolExecutor
from threading import Event
import pytest
from app.auth import connection
from app.batch_journal import claim_and_reserve, fingerprint_batch
from app.credits import balance
from app.job_queue import stage_job_inputs, claim_staged_job, heartbeat
from app.worker_recovery import recover_abandoned_jobs
from app import scalable_worker, ai_worker
from app.openai_provider import ProviderError
from test_async_failure_recovery import environment


def stage(uid, rid, now=100, ttl=500):
    uploads = [('cv.pdf', b'synthetic resume')]
    claim_and_reserve(uid, rid, fingerprint_batch('Python', uploads), 1)
    stage_job_inputs(uid, rid, 'Python', uploads, ttl_seconds=ttl, now=now)


def test_concurrent_claims_and_expired_lease_refunds(environment):
    _, uid, _, _ = environment
    before = balance(uid)
    for i in range(4):
        stage(uid, f'job-{i}')
    with ThreadPoolExecutor(max_workers=8) as pool:
        claims = list(pool.map(lambda _: claim_staged_job(lease_seconds=5, now=101), range(12)))
    claimed = [c for c in claims if c]
    assert len(claimed) == 4
    assert len({c['request_id'] for c in claimed}) == 4
    assert recover_abandoned_jobs(now=105) == {'interrupted': 0, 'refunded': 0}
    assert recover_abandoned_jobs(now=106) == {'interrupted': 4, 'refunded': 4}
    assert recover_abandoned_jobs(now=107) == {'interrupted': 0, 'refunded': 0}
    assert balance(uid) == before
    assert claim_staged_job(now=108) is None
    assert not heartbeat(uid, claimed[0]['request_id'], claimed[0]['lease_token'], now=108)
    with connection() as db:
        assert db.execute('SELECT COUNT(*) FROM analysis_job_inputs').fetchone()[0] == 0


def test_expired_queue_and_synchronous_job_are_isolated(environment):
    _, uid, _, _ = environment
    before = balance(uid)
    stage(uid, 'expired', ttl=1)
    claim_and_reserve(uid, 'sync', 'synthetic-fingerprint', 1)
    assert recover_abandoned_jobs(now=102) == {'interrupted': 1, 'refunded': 1}
    assert balance(uid) == before - 1
    with connection() as db:
        assert db.execute("SELECT state FROM analysis_jobs WHERE request_id='sync'").fetchone()[0] == 'queued'
        assert db.execute("SELECT state FROM credit_operations WHERE request_id='sync:0'").fetchone()[0] == 'reserved'


def test_worker_does_not_claim_if_budget_exhausted():
    stop = Event()
    class StopAfterWait:
        def is_set(self):
            return stop.is_set()
        def wait(self, _):
            stop.set()
    scalable_worker.run_service(StopAfterWait(),
        process=lambda **kw: pytest.fail('unexpected claim'),
        recover=lambda: {'interrupted': 0}, capacity=lambda: False,
        health=lambda: {})


def test_provider_failure_settles_and_stops(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_AI_WORKER', '1')
    monkeypatch.setenv('RESUMEPILOT_ENABLE_OPENAI', '1')
    monkeypatch.delenv('RESUMEPILOT_ENABLE_POST_COMPLETION', raising=False)
    claim = {'request_id': 'test'}
    uploads = [('ok.pdf', b'Python'), ('bad.pdf', b'Python'), ('last.pdf', b'Python')]
    calls = []
    results = []
    def analyze(*args, **kw):
        calls.append(1)
        if len(calls) == 2:
            raise ProviderError('synthetic failure')
        return {'evidence': []}
    monkeypatch.setattr(ai_worker, 'analyze_evidence', analyze)
    monkeypatch.setattr(ai_worker, 'execute_one', lambda processor, lease_seconds: (claim, processor('Python', uploads)))
    monkeypatch.setattr(ai_worker, 'persist_outcomes', lambda c, r: results.extend(r) or True)
    with pytest.raises(ai_worker.ProviderBatchFailed):
        ai_worker.process_one(lambda name, data: data.decode(), stop_on_provider_failure=True)
    assert len(calls) == 2
    assert results == [{'result': {'evidence': []}}, {'error': 'analysis_failed'}, {'error': 'analysis_failed'}]


def test_unconfirmed_service_rejects_paid_execution():
    with pytest.raises(SystemExit) as err:
        scalable_worker.main([])
    assert err.value.code == 2

import json
import pytest
from app.auth import connection
from app.batch_journal import claim_and_reserve, fingerprint_batch
from app.job_queue import stage_job_inputs, claim_staged_job
from app.worker_results import persist_success
from test_async_failure_recovery import environment


def staged(environment):
    _, uid, _, _ = environment
    uploads = [('cv.pdf', b'%PDF-1.4')]
    claim_and_reserve(uid, 'settlement', fingerprint_batch('Python', uploads), 1)
    stage_job_inputs(uid, 'settlement', 'Python', uploads)
    claim = claim_staged_job()
    assert claim is not None
    return uid, claim


def test_success_and_replay(environment):
    uid, claim = staged(environment)
    results = [{'score': 80}]
    assert persist_success(claim, results)
    assert not persist_success(claim, results)
    with connection() as db:
        row = db.execute('SELECT state,response_json FROM analysis_batches WHERE user_id=? AND request_id=?', (uid,'settlement')).fetchone()
        assert row['state'] == 'completed'
        assert json.loads(row['response_json']) == results
        assert db.execute('SELECT state FROM credit_operations WHERE user_id=? AND request_id=?', (uid,'settlement:0')).fetchone()[0] == 'completed'


def test_invalid_lease_and_result_count(environment):
    uid, claim = staged(environment)
    assert not persist_success(dict(claim, lease_token='wrong'), [{'score':80}])
    assert not persist_success(claim, [{'score':80}], now=claim['lease_until'])
    with pytest.raises(ValueError):
        persist_success(claim, [])
    with connection() as db:
        assert db.execute('SELECT state FROM credit_operations WHERE user_id=? AND request_id=?', (uid,'settlement:0')).fetchone()[0] == 'reserved'

import json
import pytest
from app.auth import connection
from app.batch_journal import claim_and_reserve, fingerprint_batch
from app.job_queue import stage_job_inputs, claim_staged_job
from app.credits import balance
from app.worker_partial import persist_outcomes
from test_async_failure_recovery import environment


def test_mixed_settlement(environment):
    _, uid, _, _ = environment
    uploads = [('a.pdf', b'%PDF-1.4'), ('b.pdf', b'%PDF-1.4')]
    before = balance(uid)
    claim_and_reserve(uid, 'mixed', fingerprint_batch('Python', uploads), 2)
    stage_job_inputs(uid, 'mixed', 'Python', uploads)
    claim = claim_staged_job()
    outcomes = [{'result': {'evidence': []}}, {'error': 'analysis_failed'}]
    with pytest.raises(ValueError):
        persist_outcomes(claim, outcomes[:1])
    assert balance(uid) == before - 2
    assert persist_outcomes(dict(claim, lease_token='wrong'), outcomes) is False
    assert persist_outcomes(claim, outcomes) is True
    assert persist_outcomes(claim, outcomes) is False
    assert balance(uid) == before - 1
    with connection() as db:
        assert json.loads(db.execute('SELECT response_json FROM analysis_batches WHERE user_id=? AND request_id=?', (uid, 'mixed')).fetchone()[0]) == outcomes
        assert [r[0] for r in db.execute('SELECT state FROM credit_operations WHERE user_id=? ORDER BY request_id', (uid,))] == ['completed', 'released']

import pytest
from app.auth import connection
from app.batch_journal import claim_and_reserve, fingerprint_batch, complete_batch
from app.retention import retention_plan, purge_completed_history
from test_async_failure_recovery import environment


def test_retention_owner_and_confirmation(environment):
    _, uid, _, _ = environment
    uploads = [('cv.pdf', b'synthetic')]
    for rid in ('old', 'active'):
        claim_and_reserve(uid, rid, fingerprint_batch('Python', uploads), 1)
    complete_batch(uid, 'old', [{'evidence': []}])
    with connection() as db:
        db.execute("UPDATE analysis_batches SET completed_at=1 WHERE user_id=? AND request_id='old'", (uid,))
    assert retention_plan(uid, retention_days=1, now=86402) == ['old']
    assert retention_plan('other', retention_days=1, now=86402) == []
    with pytest.raises(RuntimeError):
        purge_completed_history(uid, 'old')
    assert not purge_completed_history('other', 'old', confirm_offline=True)
    assert not purge_completed_history(uid, 'active', confirm_offline=True)
    assert purge_completed_history(uid, 'old', confirm_offline=True)
    assert not purge_completed_history(uid, 'old', confirm_offline=True)
    with connection() as db:
        assert db.execute("SELECT COUNT(*) FROM analysis_batches WHERE user_id=? AND request_id='active'", (uid,)).fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM credit_operations WHERE user_id=?", (uid,)).fetchone()[0] == 2

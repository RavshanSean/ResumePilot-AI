"""Synthetic scale integration: actual storage, scheduling and settlement, no provider."""
from app.auth import connection
from app.bulk_sessions import create_session
from app.bulk_storage import store_chunk
from app.bulk_completion import upload_status
from app.bulk_scheduler import schedule_bulk
from app.bulk_progress import bulk_progress
from app.job_queue import claim_staged_job, read_staged_job
from app.worker_partial import persist_outcomes
from app.credits import ensure_account
from test_async_failure_recovery import environment


def test_bulk_1001_with_library(environment, monkeypatch):
    _, uid, _, _ = environment
    monkeypatch.setenv('RESUMEPILOT_ENABLE_BULK_SCHEDULER', '1')
    from app.sync_recovery import recover_completed
    from app.saved_resumes import list_saved_resumes, delete_saved_resume
    from app.candidate_folders import list_folder, set_review_category
    monkeypatch.setenv('RESUMEPILOT_ENABLE_POST_COMPLETION', '1')
    monkeypatch.setenv('RESUMEPILOT_ENABLE_SAVED_RESUMES', '1')
    count = 1001
    data = b'synthetic resume fixture'
    with connection() as db:
        ensure_account(db, uid)
        db.execute('UPDATE credit_accounts SET balance=? WHERE user_id=?', (count, uid))
    session = create_session(uid, [len(data)] * count)
    sid = session['session_id']
    for index, start in enumerate(range(0, count, 30)):
        store_chunk(uid, sid, index, [(f'cv-{i}.pdf', data) for i in range(start, min(start+30, count))])
    assert upload_status(uid, sid)['ready']
    ids = schedule_bulk(uid, sid, 'Python')
    assert len(ids) == len(set(ids)) == 34
    assert schedule_bulk(uid, sid, 'Python') == []
    assert bulk_progress(uid, sid, 'Python')['counts']['queued'] == count
    processed = 0
    for _ in ids:
        claim = claim_staged_job(lease_seconds=3600)
        assert claim is not None and claim['user_id'] == uid
        requirements, uploads = read_staged_job(uid, claim['request_id'])
        assert requirements == 'Python'
        assert all(content == data for _, content in uploads)
        assert persist_outcomes(claim, [{'result': {'evidence': []}} for _ in uploads])
        recover_completed(uid, claim['request_id'])
        processed += len(uploads)
    assert processed == count
    assert claim_staged_job() is None
    assert bulk_progress(uid, sid, 'Python')['counts']['completed'] == count
    with connection() as db:
        assert db.execute('SELECT balance FROM credit_accounts WHERE user_id=?', (uid,)).fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM credit_operations WHERE user_id=? AND state='completed'", (uid,)).fetchone()[0] == count

    with connection() as db:
        assert db.execute('SELECT COUNT(*) FROM saved_resumes WHERE user_id=?', (uid,)).fetchone()[0] == count
        assert db.execute('SELECT COUNT(*) FROM candidate_folder_entries WHERE user_id=?', (uid,)).fetchone()[0] == count
        fid = db.execute('SELECT file_id FROM saved_job_originals WHERE user_id=? AND request_id=? AND position=0', (uid, ids[0])).fetchone()[0]
    set_review_category(uid, ids[0], 0, 'Review First')
    assert delete_saved_resume(uid, fid)
    for rid in ids:
        recover_completed(uid, rid)
    assert len(list_folder(uid, 'Review First')['items']) == 1
    with connection() as db:
        assert db.execute('SELECT COUNT(*) FROM saved_resumes WHERE user_id=?', (uid,)).fetchone()[0] == count - 1
        assert db.execute('SELECT COUNT(*) FROM candidate_folder_entries WHERE user_id=?', (uid,)).fetchone()[0] == count
        assert db.execute('SELECT balance FROM credit_accounts WHERE user_id=?', (uid,)).fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM credit_operations WHERE user_id=? AND state='completed'", (uid,)).fetchone()[0] == count

import json
import pytest
from app.auth import connection
from app.folder_sync import sync_completed_job
from app.candidate_folders import list_folder, set_review_category
from test_async_failure_recovery import environment


def test_sync_preserves_manual_review(environment):
    _, uid, _, _ = environment
    payload = [{'evidence': []}, {'error': 'analysis_failed'}, {'result': {'evidence': []}}]
    with connection() as db:
        db.execute("INSERT INTO analysis_batches(user_id,request_id,fingerprint,state,response_json,created_at,completed_at) VALUES (?,?,?,'completed',?,1,2)", (uid,'sync-test','fingerprint',json.dumps(payload)))
    assert sync_completed_job(uid, 'sync-test') == 2
    assert [x['position'] for x in list_folder(uid, 'Needs Review')['items']] == [0,2]
    set_review_category(uid, 'sync-test', 0, 'Review First')
    assert sync_completed_job(uid, 'sync-test') == 0
    assert len(list_folder(uid, 'Review First')['items']) == 1
    with pytest.raises(LookupError):
        sync_completed_job('other-owner', 'sync-test')

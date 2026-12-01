import pytest
from app.auth import connection
from app.analysis_history import list_history, read_history
from test_async_failure_recovery import environment


def test_history_pagination_and_scope(environment):
    client, uid, headers, _ = environment
    other = client.post('/api/auth/register', json={'email':'history-other@example.com','password':'SecurePassword123!'}).json()['user']['id']
    with connection() as db:
        db.executemany('INSERT INTO analysis_batches(user_id,request_id,fingerprint,state,response_json,created_at,completed_at) VALUES(?,?,?,?,?,?,?)', [(uid, rid, 'hash', 'completed', '[{"evidence":[]}]', 1, 2) for rid in ('a','b','c')] + [(other,'private','hash','completed','[]',1,3),(uid,'pending','hash','processing',None,1,None)])
    first = list_history(uid, limit=2)
    assert [x['request_id'] for x in first['items']] == ['c','b']
    second = list_history(uid, limit=2, before=first['next_cursor'])
    assert [x['request_id'] for x in second['items']] == ['a']
    assert second['next_cursor'] is None
    assert read_history(uid,'a') == [{'evidence':[]}]
    for rid in ('private','pending','missing'):
        with pytest.raises(LookupError):
            read_history(uid,rid)
    with pytest.raises(ValueError):
        list_history(uid,limit=101)

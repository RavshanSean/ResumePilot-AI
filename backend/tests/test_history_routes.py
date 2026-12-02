from test_async_failure_recovery import environment
from app.auth import connection
import json


def test_library_access(environment, monkeypatch):
    client, uid, headers, _ = environment
    path = '/api/library'
    monkeypatch.delenv('RESUMEPILOT_ENABLE_LIBRARY', raising=False)
    assert client.get(path+'/history', headers=headers).status_code == 503
    monkeypatch.setenv('RESUMEPILOT_ENABLE_LIBRARY', '1')
    assert client.get(path+'/history').status_code in (401,403)
    assert client.get(path+'/history', headers=headers).json()['items'] == []
    assert client.get(path+'/history/missing', headers=headers).status_code == 404
    assert client.get(path+'/history?before_time=1', headers=headers).status_code == 400
    with connection() as db:
        db.execute("INSERT INTO analysis_batches(user_id,request_id,fingerprint,state,response_json,created_at,completed_at) VALUES(?,?,?,'completed',?,1,2)", (uid,'test-job','fingerprint',json.dumps([{'evidence':[]}])) )
    assert client.get(path+'/history/test-job', headers=headers).json() == [{'evidence':[]}]
    assert client.post(path+'/folders/review', headers=headers, json={'request_id':'test-job','position':0,'category':'Needs Review'}).status_code == 200
    assert len(client.get(path+'/folders', headers=headers, params={'category':'Needs Review'}).json()['items']) == 1
    assert client.get(path+'/folders', headers=headers, params={'category':'invalid'}).status_code == 400
    monkeypatch.setenv('RESUMEPILOT_ENABLE_SAVED_RESUMES','1')
    assert client.get(path+'/originals', headers=headers).json()['items'] == []

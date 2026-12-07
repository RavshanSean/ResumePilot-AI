from app.batch_journal import claim_and_reserve, fingerprint_batch
from app.job_queue import stage_job_inputs, claim_staged_job
from app.worker_partial import persist_outcomes
from app.sync_recovery import recover_completed
from test_async_failure_recovery import environment


def test_recruiter_library_workflow(environment, monkeypatch):
    client, uid, headers, _ = environment
    for flag in ('LIBRARY', 'SAVED_RESUMES', 'POST_COMPLETION'):
        monkeypatch.setenv('RESUMEPILOT_ENABLE_' + flag, '1')
    uploads = [('candidate.pdf', b'synthetic resume')]
    rid = 'recruiter-workflow'
    claim_and_reserve(uid, rid, fingerprint_batch('Python', uploads), 1)
    stage_job_inputs(uid, rid, 'Python', uploads)
    claim = claim_staged_job(lease_seconds=60)
    assert claim['request_id'] == rid
    outcomes = [{'result': {'evidence': []}}]
    assert persist_outcomes(claim, outcomes)
    recover_completed(uid, rid)
    base = '/api/library'
    assert client.get(base+'/history/'+rid, headers=headers).json() == outcomes
    page = client.get(base+'/folders', headers=headers, params={'category':'Needs Review'})
    assert page.status_code == 200
    assert any(row['request_id'] == rid and row['position'] == 0 for row in page.json()['items'])
    moved = client.post(base+'/folders/review', headers=headers, json={'request_id':rid,'position':0,'category':'Review First'})
    assert moved.status_code == 200
    originals = client.get(base+'/originals', headers=headers).json()['items']
    assert len(originals) == 1
    path = base+'/originals/'+originals[0]['file_id']
    downloaded = client.get(path, headers=headers)
    assert downloaded.status_code == 200
    assert downloaded.content == uploads[0][1]
    assert 'no-store' in downloaded.headers['cache-control']
    assert client.get(path).status_code in (401, 403)
    other = client.post('/api/auth/register', json={'email':'other-recruiter@example.com','password':'SecurePassword123!'})
    assert other.status_code == 201
    other_headers = {'Authorization':'Bearer '+other.json()['access_token']}
    assert client.get(path, headers=other_headers).status_code == 404
    assert client.get(base+'/history/'+rid, headers=other_headers).status_code == 404
    assert client.delete(path, headers=other_headers).status_code == 404
    assert client.delete(path, headers=headers).status_code == 200
    recover_completed(uid, rid)
    assert client.get(path, headers=headers).status_code == 404
    assert client.get(base+'/originals', headers=headers).json()['items'] == []
    assert client.get(base+'/history/'+rid, headers=headers).json() == outcomes
    reviewed = client.get(base+'/folders', headers=headers, params={'category':'Review First'}).json()['items']
    assert any(row['request_id'] == rid and row['position'] == 0 for row in reviewed)

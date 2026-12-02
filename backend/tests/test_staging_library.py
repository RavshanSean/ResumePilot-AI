from app.batch_journal import claim_and_reserve, fingerprint_batch
from app.job_queue import stage_job_inputs, claim_staged_job
from app.worker_partial import persist_outcomes
from app.original_sync import sync_originals
from app.folder_sync import sync_completed_job
from app.saved_resumes import read_saved_resume
from test_async_failure_recovery import environment


def test_staging_library_pipeline(environment, monkeypatch):
    client, uid, headers, _ = environment
    monkeypatch.setenv('RESUMEPILOT_ENABLE_LIBRARY', '1')
    monkeypatch.setenv('RESUMEPILOT_ENABLE_SAVED_RESUMES', '1')
    uploads = [('first.pdf', b'synthetic one'), ('second.pdf', b'synthetic two')]
    rid = 'staging-library'
    claim_and_reserve(uid, rid, fingerprint_batch('Python', uploads), 2)
    stage_job_inputs(uid, rid, 'Python', uploads)
    claim = claim_staged_job(lease_seconds=60)
    assert claim['request_id'] == rid
    outcomes = [{'result': {'evidence': []}}, {'error': 'analysis_failed'}]
    assert persist_outcomes(claim, outcomes)
    assert sync_originals(uid, rid) == 2
    assert sync_originals(uid, rid) == 0
    assert sync_completed_job(uid, rid) == 1
    path = '/api/library'
    assert client.get(path+'/history/'+rid, headers=headers).json() == outcomes
    page = client.get(path+'/folders', headers=headers, params={'category':'Needs Review'}).json()
    assert [item['position'] for item in page['items']] == [0]
    response = client.post(path+'/folders/review', headers=headers, json={'request_id':rid,'position':0,'category':'Review First'})
    assert response.status_code == 200
    assert sync_completed_job(uid, rid) == 0
    assert len(client.get(path+'/folders', headers=headers, params={'category':'Review First'}).json()['items']) == 1
    originals = client.get(path+'/originals', headers=headers).json()['items']
    assert sorted(read_saved_resume(uid, item['file_id']) for item in originals) == sorted(uploads)
    assert client.get(path+'/history/'+rid).status_code in (401,403)

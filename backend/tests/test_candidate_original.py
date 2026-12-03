from test_async_failure_recovery import environment
from app.batch_journal import claim_and_reserve, fingerprint_batch, complete_batch
from app.job_queue import stage_job_inputs
from app.original_sync import sync_originals
from app.folder_sync import sync_completed_job


def test_candidate_original(environment, monkeypatch):
    client, uid, headers, _ = environment
    monkeypatch.setenv('RESUMEPILOT_ENABLE_LIBRARY','1')
    monkeypatch.setenv('RESUMEPILOT_ENABLE_SAVED_RESUMES','1')
    path = '/api/library/candidate-original/link-test/0'
    assert client.get(path, headers=headers).status_code == 404
    uploads = [('cv.pdf', b'synthetic')]
    claim_and_reserve(uid,'link-test',fingerprint_batch('Python',uploads),1)
    stage_job_inputs(uid,'link-test','Python',uploads)
    complete_batch(uid,'link-test',[{'evidence':[]}])
    sync_originals(uid,'link-test')
    sync_completed_job(uid,'link-test')
    response = client.get(path,headers=headers)
    assert response.status_code == 200
    assert response.json()['filename'] == 'cv.pdf'
    file_path = '/api/library/originals/' + response.json()['file_id']
    assert client.get(file_path,headers=headers).content == b'synthetic'
    other = client.post('/api/auth/register',json={'email':'other@example.com','password':'SecurePassword123!'})
    assert other.status_code == 201
    assert client.get(path,headers={'Authorization':'Bearer '+other.json()['access_token']}).status_code == 404
    assert client.delete(file_path,headers=headers).status_code == 200
    assert client.get(path,headers=headers).status_code == 404

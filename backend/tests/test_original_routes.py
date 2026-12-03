from app.saved_resumes import save_resume
from test_async_failure_recovery import environment


def test_original_access(environment, monkeypatch):
    client, uid, headers, _ = environment
    monkeypatch.setenv('RESUMEPILOT_ENABLE_LIBRARY', '1')
    monkeypatch.setenv('RESUMEPILOT_ENABLE_SAVED_RESUMES', '1')
    fid = save_resume(uid, 'cv.pdf', b'synthetic')
    path = '/api/library/originals/' + fid
    other = client.post('/api/auth/register', json={'email':'other-original@example.com','password':'SecurePassword123!'})
    assert other.status_code == 201
    foreign = {'Authorization': 'Bearer ' + other.json()['access_token']}
    assert client.get(path).status_code in (401,403)
    assert client.get(path, headers=foreign).status_code == 404
    assert client.delete(path, headers=foreign).status_code == 404
    response = client.get(path, headers=headers)
    assert response.status_code == 200
    assert response.content == b'synthetic'
    directives = {v.strip().lower() for v in response.headers['cache-control'].split(',')}
    assert 'no-store' in directives
    assert 'private' in directives
    assert response.headers['content-disposition'].startswith('attachment;')
    monkeypatch.delenv('RESUMEPILOT_ENABLE_SAVED_RESUMES')
    assert client.delete(path, headers=headers).status_code == 503
    monkeypatch.setenv('RESUMEPILOT_ENABLE_SAVED_RESUMES', '1')
    assert client.delete(path, headers=headers).json() == {'deleted': True}
    assert client.get(path, headers=headers).status_code == 404
    assert client.delete(path, headers=headers).status_code == 404

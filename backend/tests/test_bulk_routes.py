from test_async_failure_recovery import environment


def test_bulk_disabled(environment, monkeypatch):
    client, _, headers, _ = environment
    monkeypatch.delenv('RESUMEPILOT_ENABLE_BULK_UPLOAD', raising=False)
    assert client.post('/api/bulk/sessions', json={'sizes':[3]}, headers=headers).status_code == 503


def test_bulk_upload(environment, monkeypatch):
    import pymupdf
    with pymupdf.open() as document:
        document.new_page().insert_text((72, 72), "Python engineer")
        pdf_data = document.tobytes()

    client, _, headers, _ = environment
    monkeypatch.setenv('RESUMEPILOT_ENABLE_BULK_UPLOAD','1')
    assert client.post('/api/bulk/sessions', json={'sizes':[len(pdf_data)]}).status_code in (401,403)
    response = client.post('/api/bulk/sessions', json={'sizes':[len(pdf_data)]}, headers=headers)
    assert response.status_code == 201, response.text
    path = '/api/bulk/sessions/'+response.json()['session_id']
    assert client.get(path, headers=headers).json()['ready'] is False
    assert client.post(path+'/chunks/0', files=[('files',('a.pdf',pdf_data,'application/pdf'))], headers=headers).status_code == 201
    assert client.get(path, headers=headers).json()['ready'] is True
    assert client.post(path+'/chunks/0', files=[('files',('a.pdf',pdf_data,'application/pdf'))], headers=headers).status_code == 400
    assert client.get('/api/bulk/sessions/missing', headers=headers).status_code == 404

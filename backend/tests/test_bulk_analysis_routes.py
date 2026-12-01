import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import bulk_analysis_routes as routes

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_BULK_UPLOAD', '1')
    monkeypatch.setenv('RESUMEPILOT_ENABLE_BULK_SCHEDULER', '1')
    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides[routes.current_user] = lambda: {'id': 'owner'}
    return TestClient(app)


def test_schedule(client, monkeypatch):
    def schedule(uid, sid, req):
        assert (uid, sid, req) == ('owner', 'session', 'Python')
        return ['job']
    monkeypatch.setattr(routes, 'schedule_bulk', schedule)
    r = client.post('/api/bulk/sessions/session/schedule', json={'requirements':'Python'})
    assert r.status_code == 202
    assert r.json() == {'newly_scheduled_chunks':1}


def test_progress(client, monkeypatch):
    monkeypatch.setattr(routes, 'bulk_progress', lambda uid, sid, req: {'file_count':1001})
    assert client.post('/api/bulk/sessions/session/progress', json={'requirements':'Python'}).json() == {'file_count':1001}


def test_disabled(client, monkeypatch):
    monkeypatch.delenv('RESUMEPILOT_ENABLE_BULK_SCHEDULER')
    for action in ('schedule', 'progress'):
        assert client.post('/api/bulk/sessions/session/'+action, json={'requirements':'Python'}).status_code == 503


def test_missing_session(client, monkeypatch):
    def missing(*args):
        raise LookupError()
    monkeypatch.setattr(routes, 'bulk_progress', missing)
    assert client.post('/api/bulk/sessions/session/progress', json={'requirements':'Python'}).status_code == 404

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from app.security_headers import SecurityHeaders


@pytest.mark.parametrize('status', [200, 401, 404, 422, 503])
def test_private_api_headers(status):
    app = FastAPI()
    app.add_middleware(SecurityHeaders)

    @app.get('/api/private')
    def endpoint():
        if status != 200:
            raise HTTPException(status, 'Unavailable')
        return {'ok': True}

    response = TestClient(app).get('/api/private')
    assert response.status_code == status
    assert response.headers['cache-control'] == 'no-store, private'
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert response.headers['x-frame-options'] == 'DENY'
    assert response.headers['referrer-policy'] == 'no-referrer'


def test_non_api_cache_unchanged():
    app = FastAPI()
    app.add_middleware(SecurityHeaders)
    response = TestClient(app).get('/openapi.json')
    assert response.status_code == 200
    assert 'cache-control' not in response.headers

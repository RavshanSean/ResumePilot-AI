import os
import secrets
import time
from fastapi.testclient import TestClient
from app.postgres_adapter import connection
from app.main import app

assert os.environ.get('RESUMEPILOT_DATABASE_ENGINE') == 'postgres-rehearsal'
assert os.environ.get('RESUMEPILOT_POSTGRES_ENABLED') == '1'
with connection(write=False) as db:
    assert db.execute('SELECT current_schema()').fetchone()[0] == 'migration_rehearsal'
    assert db.execute('SELECT current_user').fetchone()[0] == 'resumepilot_app'
print('PASS: isolated restricted database')
with TestClient(app, raise_server_exceptions=True) as client:
    assert client.get('/api/health').status_code == 200
    print('PASS: application lifespan and health')
    r = client.post('/api/analyze', data={'requirements':'synthetic'}, files={'files':('test.pdf',b'%PDF-test','application/pdf')})
    assert r.status_code == 401, r.status_code
    print('PASS: unauthenticated analysis denied')
    rid = r.headers.get('x-request-id')
    assert rid
    with connection(write=False) as db:
        assert db.execute('SELECT 1 FROM request_diagnostics WHERE request_id=? AND status=401',(rid,)).fetchone()
    print('PASS: request diagnostics persisted to PostgreSQL')
print('ALL BACKEND STARTUP SMOKE CHECKS PASSED')

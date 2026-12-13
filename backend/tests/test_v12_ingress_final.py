"""V12 ingress tests. Explicitly exercise protection without regression bypass."""
import asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import api_protection as p


def ready(tmp_path, monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_DATABASE', str(tmp_path/'limits.sqlite'))
    monkeypatch.delenv('RESUMEPILOT_API_PROTECTION', raising=False)
    monkeypatch.delenv('RESUMEPILOT_TRUSTED_PROXY_CIDRS', raising=False)


def test_untrusted_forwarded_header_is_ignored(tmp_path, monkeypatch):
    ready(tmp_path, monkeypatch)
    scope={'client': ('203.0.113.10', 80), 'headers': [(b'x-forwarded-for', b'1.2.3.4')]}
    assert p.client_address(scope) == '203.0.113.10'


def test_trusted_proxy_ignores_left_side_spoof(tmp_path, monkeypatch):
    ready(tmp_path, monkeypatch)
    monkeypatch.setenv('RESUMEPILOT_TRUSTED_PROXY_CIDRS', '10.0.0.2/32')
    scope={'client': ('10.0.0.2', 80), 'headers': [(b'x-forwarded-for', b'1.2.3.4, 203.0.113.10')]}
    assert p.client_address(scope) == '203.0.113.10'


def test_invalid_trusted_proxy_config_fails_closed(tmp_path, monkeypatch):
    ready(tmp_path, monkeypatch)
    monkeypatch.setenv('RESUMEPILOT_TRUSTED_PROXY_CIDRS', '0.0.0.0/0')
    import pytest
    with pytest.raises(ValueError):
        p.client_address({'client': ('203.0.113.10', 80), 'headers': []})


def test_missing_length_streaming_body_is_bounded(tmp_path, monkeypatch):
    ready(tmp_path, monkeypatch)
    monkeypatch.setattr(p, 'MAX_BODY', 9)
    async def scenario():
        seen=[]
        frames=[{'type':'http.request', 'body':b'abcdef', 'more_body':True},
                {'type':'http.request', 'body':b'ghijkl', 'more_body':False}]
        async def downstream(scope, receive, send):
            while True:
                message=await receive()
                if not message.get('more_body',False):
                    break
        async def receive():
            return frames.pop(0)
        async def send(msg):
            seen.append(msg)
        middleware=p.APIProtection(downstream)
        await middleware({'type':'http','path':'/api/test', 'method':'POST',
                          'client':('198.51.100.20',2000),'headers':[]},receive,send)
        assert any(msg['type']=='http.response.start' and msg['status']==413 for msg in seen)
        assert middleware.active==0
    asyncio.run(scenario())


def test_lying_content_length_stream_is_bounded(tmp_path, monkeypatch):
    ready(tmp_path, monkeypatch)
    monkeypatch.setattr(p, 'MAX_BODY', 3)
    async def scenario():
        seen=[]
        async def downstream(scope, receive, send):
            await receive()
        async def receive():
            return {'type':'http.request','body':b'oversized','more_body':False}
        async def send(msg):
            seen.append(msg)
        await p.APIProtection(downstream)(
            {'type':'http','path':'/api/test','method':'POST','client':('198.51.100.21',22),
             'headers':[(b'content-length',b'1')]}, receive, send)
        assert next(m['status'] for m in seen if m['type']=='http.response.start')==413
    asyncio.run(scenario())


def test_duplicate_content_length_rejected(tmp_path, monkeypatch):
    ready(tmp_path, monkeypatch)
    app=FastAPI()
    app.add_middleware(p.APIProtection)
    @app.post('/api/test')
    def test(): return {'ok':True}
    with TestClient(app) as c:
        resp=c.post('/api/test', content=b'x', headers={'content-length':'notanumber'})
        assert resp.status_code == 400


def test_source_quota_does_not_include_global_row(tmp_path, monkeypatch):
    ready(tmp_path, monkeypatch)
    monkeypatch.setattr(p,'MAX_SOURCES',1)
    assert p.reserve_request('one',now=60)
    assert p.reserve_request('one',now=60)
    assert not p.reserve_request('two',now=60)

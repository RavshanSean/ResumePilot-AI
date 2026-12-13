import asyncio
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import api_protection as protection


def setup_database(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "RESUMEPILOT_DATABASE",
        str(tmp_path / "limits.sqlite")
    )
    monkeypatch.delenv(
        "RESUMEPILOT_API_PROTECTION", raising=False
    )


def test_source_limit(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    monkeypatch.setattr(protection, "SOURCE_LIMIT", 3)

    for _ in range(3):
        assert protection.reserve_request("client-a", now=60)

    assert not protection.reserve_request("client-a", now=60)
    assert protection.reserve_request("client-b", now=60)


def test_window_reset(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    monkeypatch.setattr(protection, "SOURCE_LIMIT", 1)

    assert protection.reserve_request("client", now=60)
    assert not protection.reserve_request("client", now=61)
    assert protection.reserve_request("client", now=120)


def test_global_limit(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    monkeypatch.setattr(protection, "GLOBAL_LIMIT", 2)

    assert protection.reserve_request("a", now=60)
    assert protection.reserve_request("b", now=60)
    assert not protection.reserve_request("c", now=60)


def test_atomic_concurrent_reservations(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    monkeypatch.setattr(protection, "SOURCE_LIMIT", 5)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(
            lambda _: protection.reserve_request("same", now=60),
            range(20)
        ))

    assert sum(results) == 5


def test_http_limits(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    monkeypatch.setattr(protection, "SOURCE_LIMIT", 2)

    app = FastAPI()
    app.add_middleware(protection.APIProtection)

    @app.get("/api/test")
    def endpoint():
        return {"ok": True}

    @app.get("/api/health")
    def health():
        return {"ok": True}

    with TestClient(app) as client:
        assert client.get("/api/test").status_code == 200
        assert client.get("/api/test").status_code == 200
        assert client.get("/api/test").status_code == 429
        assert client.get("/api/health").status_code == 200


def test_oversized_request(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    monkeypatch.setattr(protection, "MAX_BODY", 10)

    app = FastAPI()
    app.add_middleware(protection.APIProtection)

    @app.post("/api/test")
    def endpoint():
        return {"ok": True}

    with TestClient(app) as client:
        assert client.post(
            "/api/test", content=b"x" * 11
        ).status_code == 413


def test_concurrency_limit(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    monkeypatch.setattr(protection, "CONCURRENCY_LIMIT", 2)
    monkeypatch.setattr(
        protection, "reserve_request", lambda _: True
    )

    async def scenario():
        release = asyncio.Event()
        ready = asyncio.Event()
        entered = 0

        async def downstream(scope, receive, send):
            nonlocal entered
            entered += 1
            if entered == 2:
                ready.set()
            await release.wait()

        middleware = protection.APIProtection(downstream)
        messages = []

        async def send(message):
            messages.append(message)

        async def receive():
            return {"type": "http.disconnect"}

        scope = {
            "type": "http",
            "path": "/api/test",
            "headers": [],
            "client": ("test", 1234),
        }

        tasks = [
            asyncio.create_task(
                middleware(scope, receive, send)
            )
            for _ in range(2)
        ]

        try:
            await asyncio.wait_for(ready.wait(), timeout=5)
            await middleware(scope, receive, send)
            assert any(
                m.get("status") == 429 for m in messages
            )
        finally:
            release.set()
            await asyncio.gather(*tasks)

        assert middleware.active == 0

    asyncio.run(scenario())

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api_protection import APIProtection


def make_app():
    app = FastAPI()
    app.add_middleware(APIProtection)

    @app.get("/api/test")
    def endpoint():
        return {"ok": True}

    @app.get("/api/health")
    def health():
        return {"ok": True}

    return app


def test_rate_limit(monkeypatch):
    monkeypatch.delenv(
        "RESUMEPILOT_API_PROTECTION", raising=False
    )

    with TestClient(make_app()) as client:
        for _ in range(300):
            assert client.get("/api/test").status_code == 200

        response = client.get("/api/test")
        assert response.status_code == 429
        assert "Retry-After" in response.headers


def test_health_remains_available(monkeypatch):
    monkeypatch.delenv(
        "RESUMEPILOT_API_PROTECTION", raising=False
    )

    with TestClient(make_app()) as client:
        for _ in range(301):
            client.get("/api/test")

        assert client.get("/api/test").status_code == 429
        assert client.get("/api/health").status_code == 200


def test_fresh_instance_has_independent_limit(monkeypatch):
    monkeypatch.delenv(
        "RESUMEPILOT_API_PROTECTION", raising=False
    )

    with TestClient(make_app()) as client:
        assert client.get("/api/test").status_code == 200

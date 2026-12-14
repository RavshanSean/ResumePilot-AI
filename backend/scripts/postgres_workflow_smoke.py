import secrets
import time
from fastapi.testclient import TestClient
from app.main import app
from app.postgres_adapter import connection
from app.credits import balance, reserve, finish
from app.support import reserve_request
from fastapi import HTTPException

email = f"pg-test-{secrets.token_hex(12)}@example.invalid"
password = secrets.token_urlsafe(32)
uid = None

with connection(write=False) as db:
    assert db.execute("SELECT current_user").fetchone()[0] == "resumepilot_app"
    assert db.execute("SELECT current_schema()").fetchone()[0] == "migration_rehearsal"

print("PASS: Restricted rehearsal database")

try:
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/register",
            json={"email": email, "password": password}
        )
        assert response.status_code == 201, response.status_code
        uid = response.json()["user"]["id"]
        print("PASS: Account registration")

        response = client.post(
            "/api/auth/login",
            json={"email": email, "password": password}
        )
        assert response.status_code == 200, response.status_code

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/api/auth/me", headers=headers)
        assert response.status_code == 200, response.status_code
        print("PASS: Login and authenticated account access")

        initial = balance(uid)
        assert initial == 5

        rid = secrets.token_hex(16)
        reserve(uid, rid)
        assert balance(uid) == initial - 1

        finish(uid, rid, False)
        assert balance(uid) == initial
        print("PASS: Credit reservation and refund")

        for _ in range(3):
            reserve_request(uid)

        try:
            reserve_request(uid)
        except HTTPException as exc:
            assert exc.status_code == 429
        else:
            raise AssertionError("Support limit not enforced")

        print("PASS: Support request limits")

        response = client.post(
            "/api/auth/logout-all",
            headers=headers
        )
        assert response.status_code == 200

        response = client.get("/api/auth/me", headers=headers)
        assert response.status_code == 401
        print("PASS: Session revocation")

finally:
    with connection() as db:
        if uid is None:
            row = db.execute(
                "SELECT id FROM users WHERE email=?",
                (email,)
            ).fetchone()
            uid = row[0] if row else None

        if uid:
            db.execute(
                "DELETE FROM support_attempts WHERE user_id=?",
                (uid,)
            )
            db.execute(
                "DELETE FROM request_diagnostics WHERE user_id=?",
                (uid,)
            )
            db.execute(
                "DELETE FROM users WHERE id=?",
                (uid,)
            )

        db.execute(
            "DELETE FROM auth_login_attempts WHERE email=?",
            (email,)
        )

    print("PASS: Synthetic account cleanup")

print("ALL AUTHENTICATED WORKFLOW CHECKS PASSED")

"""Bounded API admission control with shared SQLite rate limits."""
import asyncio
import hashlib
import os
import sqlite3
import time

from starlette.responses import JSONResponse
from app.auth import database_path

SOURCE_LIMIT = 300
GLOBAL_LIMIT = 3000
CONCURRENCY_LIMIT = 32
MAX_SOURCES = 10000
MAX_BODY = 320 * 1024 * 1024


def reserve_request(address, now=None):
    window = int(time.time() if now is None else now) // 60
    source = hashlib.sha256(address.encode()).hexdigest()

    with sqlite3.connect(database_path(), timeout=3) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS api_rate_windows (
                window INTEGER NOT NULL,
                source TEXT NOT NULL,
                count INTEGER NOT NULL,
                PRIMARY KEY(window, source)
            )
        """)

        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "DELETE FROM api_rate_windows WHERE window < ?",
            (window,)
        )

        def count(key):
            row = db.execute(
                """SELECT count FROM api_rate_windows
                   WHERE window=? AND source=?""",
                (window, key)
            ).fetchone()
            return row[0] if row else 0

        if count("*") >= GLOBAL_LIMIT:
            return False

        if count(source) >= SOURCE_LIMIT:
            return False

        sources = db.execute(
            """SELECT COUNT(*) FROM api_rate_windows
               WHERE window=?""",
            (window,)
        ).fetchone()[0]

        if sources >= MAX_SOURCES and count(source) == 0:
            return False

        for key in ("*", source):
            db.execute("""
                INSERT INTO api_rate_windows(window,source,count)
                VALUES(?,?,1)
                ON CONFLICT(window,source)
                DO UPDATE SET count=count+1
            """, (window, key))

        return True


class APIProtection:
    def __init__(self, app):
        self.app = app
        self.active = 0
        self.lock = asyncio.Lock()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        if (
            os.getenv("PYTEST_CURRENT_TEST")
            and os.getenv("RESUMEPILOT_API_PROTECTION") == "test"
        ):
            return await self.app(scope, receive, send)

        path = scope.get("path", "")
        if not path.startswith("/api/") or path == "/api/health":
            return await self.app(scope, receive, send)

        async def reject(status, message):
            response = JSONResponse(
                {"detail": message},
                status_code=status,
                headers={"Retry-After": "60"}
                if status == 429 else {},
            )
            await response(scope, receive, send)

        headers = [
            value for key, value in scope.get("headers", [])
            if key.lower() == b"content-length"
        ]

        if headers:
            try:
                if len(headers) != 1 or not headers[0].isdigit():
                    raise ValueError()
                length = int(headers[0])
            except ValueError:
                return await reject(400, "Invalid request length.")

            if length > MAX_BODY:
                return await reject(413, "Request too large.")

        async with self.lock:
            if self.active >= CONCURRENCY_LIMIT:
                admitted = False
            else:
                self.active += 1
                admitted = True

        if not admitted:
            return await reject(429, "Server busy. Try again shortly.")

        try:
            client = scope.get("client")
            address = client[0] if client else "unknown"

            try:
                allowed = await asyncio.to_thread(
                    reserve_request, address
                )
            except sqlite3.Error:
                return await reject(
                    503, "Request protection temporarily unavailable."
                )

            if not allowed:
                return await reject(
                    429, "Request limit reached. Try again shortly."
                )

            await self.app(scope, receive, send)
        finally:
            async with self.lock:
                self.active -= 1

"""Private, bounded request diagnostics; never stores payloads or exception messages."""
import contextvars
from app.runtime_database import postgres_runtime, service_connection
import json
import logging
import re
import secrets
import sqlite3
import time
import traceback
from pathlib import Path
from starlette.concurrency import run_in_threadpool

_context = contextvars.ContextVar("diagnostic_context", default=None)

def identify(user_id):
    ctx = _context.get()
    if ctx is not None and isinstance(user_id, str) and re.fullmatch(r"[a-f0-9]{32}", user_id):
        ctx["user_id"] = user_id

def capture(exc, component):
    ctx = _context.get()
    if ctx is None or len(ctx["errors"]) >= 20:
        return
    frames = [{"file": Path(f.filename).name, "line": f.lineno, "function": f.name} for f in traceback.extract_tb(exc.__traceback__)[-20:]]
    ctx["errors"].append({"component": component, "type": type(exc).__name__, "frames": frames})

def persist(ctx):
    from app.auth import connection
    with connection() as db:
        if not postgres_runtime():
            db.execute("""CREATE TABLE IF NOT EXISTS request_diagnostics (
                request_id TEXT PRIMARY KEY, created_at INTEGER NOT NULL, user_id TEXT,
                method TEXT, route TEXT, status INTEGER, duration_ms INTEGER, errors TEXT NOT NULL)""")
        if not postgres_runtime():
            db.execute("CREATE INDEX IF NOT EXISTS diag_user_time ON request_diagnostics(user_id,created_at)")
        if not postgres_runtime():
            db.execute("CREATE INDEX IF NOT EXISTS diag_time ON request_diagnostics(created_at)")
        db.execute("DELETE FROM request_diagnostics WHERE created_at < ?", (int(time.time())-90*86400,))
        db.execute("INSERT INTO request_diagnostics VALUES (?,?,?,?,?,?,?,?)", (ctx["request_id"],ctx["created_at"],ctx.get("user_id"),ctx["method"],ctx["route"],ctx["status"],ctx["duration_ms"],json.dumps(ctx["errors"])))

class DiagnosticsMiddleware:
    def __init__(self, app): self.app = app
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        ctx = {"request_id": secrets.token_hex(16), "created_at": int(time.time()), "method": scope["method"] if scope["method"] in ("GET","POST","PUT","PATCH","DELETE","OPTIONS","HEAD") else "OTHER", "status": 500, "errors": []}
        token = _context.set(ctx)
        start = time.monotonic()
        async def traced_send(message):
            if message["type"] == "http.response.start":
                ctx["status"] = message["status"]
                message["headers"] = list(message.get("headers", [])) + [(b"x-request-id",ctx["request_id"].encode())]
            await send(message)
        try:
            await self.app(scope, receive, traced_send)
        except Exception as exc:
            capture(exc,"http")
            raise
        finally:
            ctx["route"] = getattr(scope.get("route"), "path", "unmatched")
            ctx["duration_ms"] = int((time.monotonic()-start)*1000)
            try:
                await run_in_threadpool(persist,ctx)
            except Exception:
                logging.getLogger(__name__).warning("Diagnostic storage failed request_id=%s",ctx["request_id"])
            finally:
                _context.reset(token)

def main():
    import argparse
    from app.auth import database_path
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(); g.add_argument("--email"); g.add_argument("--request-id")
    p.add_argument("--errors",action="store_true"); p.add_argument("--limit",type=int,default=50)
    a=p.parse_args()
    with service_connection(database_path(), write=False) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='request_diagnostics'").fetchone():
            print("[]"); return
        clauses=["created_at >= ?"]; args=[int(time.time())-90*86400]
        if a.email:
            clauses.append("user_id IN (SELECT id FROM users WHERE email=?)"); args.append(a.email.strip().lower())
        if a.request_id:
            clauses.append("request_id=?"); args.append(a.request_id)
        if a.errors: clauses.append("(status>=400 OR errors!='[]')")
        args.append(max(1,min(a.limit,500)))
        tie = "request_id" if postgres_runtime() else "rowid"
        rows=db.execute("SELECT * FROM request_diagnostics WHERE "+" AND ".join(clauses)+f" ORDER BY created_at DESC,{tie} DESC LIMIT ?",args)
        print(json.dumps([dict(r) | {"errors":json.loads(r["errors"])} for r in rows],indent=2))
if __name__ == "__main__": main()

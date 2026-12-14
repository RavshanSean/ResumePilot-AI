"""Privacy-minimized operational metrics. No request bodies or credentials."""
import sqlite3
import time
import logging
from app.auth import database_path
from app.runtime_database import postgres_runtime, service_connection


def record(kind, outcome, provider=None, usage=None):
    try:
        usage = usage if isinstance(usage, dict) else {}
        def count(key):
            value = usage.get(key)
            return value if type(value) is int and 0 <= value <= 1000000000 else None
        with service_connection(database_path(), timeout=3) as db:
            if not postgres_runtime():
                db.execute("""CREATE TABLE IF NOT EXISTS operational_events (
                    id INTEGER PRIMARY KEY, created_at INTEGER NOT NULL,
                    kind TEXT NOT NULL, outcome TEXT NOT NULL, provider TEXT,
                    input_tokens INTEGER, output_tokens INTEGER)""")
            if not postgres_runtime():
                db.execute("CREATE INDEX IF NOT EXISTS operational_events_time ON operational_events(created_at)")
            db.execute("DELETE FROM operational_events WHERE created_at < ?", (int(time.time())-90*86400,))
            db.execute("INSERT INTO operational_events(created_at,kind,outcome,provider,input_tokens,output_tokens) VALUES(?,?,?,?,?,?)",
                       (int(time.time()),kind,outcome,provider,count('prompt_tokens'),count('completion_tokens')))
    except Exception:
        logging.getLogger(__name__).warning('Operational metric write failed')


def summarize(db, now):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='operational_events'").fetchone():
        return {"window_days":30,"events":[],"ai_token_usage":None,"support_delivery_success_count":0}
    rows=db.execute("""SELECT kind,outcome,provider,COUNT(*),SUM(input_tokens),SUM(output_tokens),COUNT(input_tokens),COUNT(output_tokens)
        FROM operational_events WHERE created_at>=? GROUP BY kind,outcome,provider""",(now-30*86400,)).fetchall()
    events=[dict(zip(('kind','outcome','provider','count','input_tokens','output_tokens','input_samples','output_samples'),r)) for r in rows]
    return {"window_days":30,"events":events,
            "ai_token_usage":[e for e in events if e['kind']=='ai' and e['outcome']=='response'],
            "support_delivery_success_count":sum(e['count'] for e in events if e['kind']=='support' and e['outcome']=='accepted')}

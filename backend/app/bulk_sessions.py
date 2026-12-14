"""Persistent, owner-scoped bulk upload session metadata."""
import json
import secrets
import time
from app.auth import connection
from app.bulk_upload import plan_chunks



def _postgres_runtime():
    import os
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"


def initialize_bulk_sessions():
    if _postgres_runtime():
        return
    with connection() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS bulk_upload_sessions (
            session_id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
            sizes_json TEXT NOT NULL, created_at INTEGER NOT NULL)''')
        db.execute('CREATE INDEX IF NOT EXISTS bulk_sessions_owner ON bulk_upload_sessions(user_id)')


def create_session(user_id, sizes):
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError('Invalid owner.')
    chunks = plan_chunks(sizes)
    session_id = secrets.token_hex(24)
    initialize_bulk_sessions()
    with connection() as db:
        db.execute('INSERT INTO bulk_upload_sessions VALUES (?, ?, ?, ?)',
                   (session_id, user_id, json.dumps(list(sizes)), int(time.time())))
    return {'session_id': session_id, 'file_count': len(sizes), 'chunks': chunks}


def get_session(user_id, session_id):
    initialize_bulk_sessions()
    with connection() as db:
        row = db.execute('SELECT sizes_json FROM bulk_upload_sessions WHERE user_id=? AND session_id=?',
                         (user_id, session_id)).fetchone()
    if row is None:
        return None
    sizes = json.loads(row[0])
    return {'session_id': session_id, 'file_count': len(sizes), 'chunks': plan_chunks(sizes)}

"""Owner-scoped chunk manifest validation; no file persistence yet."""
import json
from app.auth import connection
from app.bulk_sessions import initialize_bulk_sessions
from app.bulk_upload import plan_chunks



def _postgres_runtime():
    import os
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"


def register_chunk(user_id, session_id, index, sizes):
    """Record a validated chunk manifest, not proof of uploaded bytes."""
    if type(index) is not int or index < 0 or not isinstance(sizes, (list, tuple)):
        raise ValueError('Invalid chunk.')
    initialize_bulk_sessions()
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        if not _postgres_runtime():
            db.execute('''CREATE TABLE IF NOT EXISTS bulk_chunk_manifests (
                session_id TEXT NOT NULL, chunk_index INTEGER NOT NULL,
                PRIMARY KEY(session_id, chunk_index),
                FOREIGN KEY(session_id) REFERENCES bulk_upload_sessions(session_id) ON DELETE CASCADE)''')
        row = db.execute('SELECT sizes_json FROM bulk_upload_sessions WHERE user_id=? AND session_id=?', (user_id, session_id)).fetchone()
        if row is None:
            raise LookupError('Session unavailable.')
        expected = json.loads(row[0])
        chunks = plan_chunks(expected)
        if index >= len(chunks):
            raise ValueError('Invalid chunk index.')
        start, end = chunks[index]
        if any(type(n) is not int for n in sizes) or list(sizes) != expected[start:end]:
            raise ValueError('Chunk does not match manifest.')
        cursor = db.execute('INSERT OR IGNORE INTO bulk_chunk_manifests VALUES (?, ?)', (session_id, index))
        return cursor.rowcount == 1

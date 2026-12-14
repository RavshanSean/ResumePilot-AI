"""Temporary chunk storage; no HTTP exposure or permanent retention."""
import json
from app.auth import connection
from app.bulk_sessions import initialize_bulk_sessions
from app.bulk_upload import plan_chunks
from app.temporary_storage import store_resume, delete_resume



def _postgres_runtime():
    import os
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"


def store_chunk(user_id, session_id, index, uploads):
    if type(index) is not int or index < 0 or not isinstance(uploads, (list, tuple)) or not 1 <= len(uploads) <= 30:
        raise ValueError('Invalid chunk.')
    initialize_bulk_sessions()
    with connection() as db:
        if not _postgres_runtime():
            db.execute('''CREATE TABLE IF NOT EXISTS bulk_stored_files (
                session_id TEXT NOT NULL, position INTEGER NOT NULL, file_id TEXT NOT NULL UNIQUE,
                PRIMARY KEY(session_id, position),
                FOREIGN KEY(session_id) REFERENCES bulk_upload_sessions(session_id) ON DELETE CASCADE,
                FOREIGN KEY(file_id) REFERENCES temporary_resume_files(file_id) ON DELETE CASCADE)''')
        row = db.execute('SELECT sizes_json FROM bulk_upload_sessions WHERE user_id=? AND session_id=?', (user_id, session_id)).fetchone()
        if row is None:
            raise LookupError('Session unavailable.')
        sizes = json.loads(row[0])
        chunks = plan_chunks(sizes)
        if index >= len(chunks):
            raise ValueError('Invalid chunk index.')
        start, end = chunks[index]
        if len(uploads) != end-start or any(not isinstance(data, bytes) for _, data in uploads) or [len(data) for _, data in uploads] != sizes[start:end]:
            raise ValueError('Chunk does not match manifest.')
        if db.execute('SELECT 1 FROM bulk_stored_files WHERE session_id=? AND position>=? AND position<?', (session_id,start,end)).fetchone():
            raise ValueError('Chunk already stored.')
    ids = []
    try:
        for name, data in uploads:
            ids.append(store_resume(user_id, name, data, ttl_seconds=86400))
        with connection() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM bulk_upload_sessions WHERE user_id=? AND session_id=?', (user_id,session_id)).fetchone():
                raise LookupError('Session unavailable.')
            db.executemany('INSERT INTO bulk_stored_files VALUES (?, ?, ?)', [(session_id,start+i,fid) for i,fid in enumerate(ids)])
    except BaseException:
        for fid in ids:
            delete_resume(user_id, fid)
        raise
    return ids

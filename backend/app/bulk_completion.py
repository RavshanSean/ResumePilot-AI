"""Owner-scoped readiness snapshot, not a permanent completion guarantee."""
import json
import time
from app.auth import connection


def upload_status(user_id, session_id, now=None):
    now = int(time.time()) if now is None else int(now)
    with connection() as db:
        db.execute('BEGIN')
        row = db.execute('SELECT sizes_json FROM bulk_upload_sessions WHERE user_id=? AND session_id=?', (user_id, session_id)).fetchone()
        if row is None:
            raise LookupError('Session unavailable.')
        sizes = json.loads(row[0])
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bulk_stored_files'").fetchone()
        positions = [] if not exists else db.execute('''SELECT b.position, f.byte_count FROM bulk_stored_files b
            JOIN temporary_resume_files f ON f.file_id=b.file_id
            WHERE b.session_id=? AND f.user_id=? AND f.expires_at>?''', (session_id, user_id, now)).fetchall()
        valid = {p for p, n in positions if 0 <= p < len(sizes) and n == sizes[p]}
        return {'file_count': len(sizes), 'uploaded_count': len(valid), 'ready': len(valid) == len(sizes)}

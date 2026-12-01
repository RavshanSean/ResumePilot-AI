"""Read verified bulk inputs one bounded chunk at a time; no billing or scheduling."""
import hashlib
import json
from app.auth import connection
from app.bulk_sessions import initialize_bulk_sessions
from app.bulk_completion import upload_status
from app.bulk_upload import plan_chunks
from app.temporary_storage import read_resume


def iter_analysis_chunks(user_id, session_id, requirements):
    if not isinstance(requirements, str) or not requirements.strip() or len(requirements) > 20000:
        raise ValueError('Invalid requirements.')
    initialize_bulk_sessions()
    if not upload_status(user_id, session_id)['ready']:
        raise ValueError('Upload incomplete or expired.')
    with connection() as db:
        row = db.execute('SELECT sizes_json FROM bulk_upload_sessions WHERE user_id=? AND session_id=?', (user_id, session_id)).fetchone()
        if row is None:
            raise LookupError('Session unavailable.')
        sizes = json.loads(row[0])
    for index, (start, end) in enumerate(plan_chunks(sizes)):
        with connection() as db:
            rows = db.execute('''SELECT b.position, b.file_id FROM bulk_stored_files b
                JOIN bulk_upload_sessions s ON s.session_id=b.session_id
                WHERE s.user_id=? AND b.session_id=? AND b.position>=? AND b.position<? ORDER BY b.position''', (user_id, session_id, start, end)).fetchall()
        if [r[0] for r in rows] != list(range(start, end)):
            raise ValueError('Chunk incomplete.')
        uploads = [read_resume(user_id, r[1]) for r in rows]
        if [len(data) for _, data in uploads] != sizes[start:end]:
            raise ValueError('Chunk size mismatch.')
        digest = hashlib.sha256(json.dumps([user_id, session_id, requirements, index], ensure_ascii=True).encode()).hexdigest()
        yield 'bulk-' + digest, uploads

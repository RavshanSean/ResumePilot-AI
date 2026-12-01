"""Read-only bulk scheduling progress, including unstaged jobs."""
import hashlib
import json
from app.auth import connection
from app.bulk_sessions import initialize_bulk_sessions
from app.bulk_upload import plan_chunks


def bulk_progress(user_id, session_id, requirements):
    if not isinstance(requirements, str) or not requirements.strip() or len(requirements) > 20000:
        raise ValueError('Invalid requirements.')
    initialize_bulk_sessions()
    counts = dict(unscheduled=0, unstaged=0, queued=0, leased=0, completed=0, interrupted=0, unknown=0)
    with connection() as db:
        db.execute('BEGIN')
        row = db.execute('SELECT sizes_json FROM bulk_upload_sessions WHERE user_id=? AND session_id=?', (user_id, session_id)).fetchone()
        if row is None:
            raise LookupError('Session unavailable.')
        chunks = plan_chunks(json.loads(row[0]))
        for index, (start, end) in enumerate(chunks):
            digest = hashlib.sha256(json.dumps([user_id, session_id, requirements, index], ensure_ascii=True).encode()).hexdigest()
            rid = 'bulk-' + digest
            job = db.execute('''SELECT j.state, EXISTS(SELECT 1 FROM analysis_job_requirements r WHERE r.user_id=b.user_id AND r.request_id=b.request_id)
                FROM analysis_batches b LEFT JOIN analysis_jobs j ON j.user_id=b.user_id AND j.request_id=b.request_id
                WHERE b.user_id=? AND b.request_id=?''', (user_id, rid)).fetchone()
            state = 'unscheduled' if job is None else job[0]
            if state == 'queued' and not job[1]:
                state = 'unstaged'
            counts[state if state in counts else 'unknown'] += end-start
    return {'file_count': sum(counts.values()), 'chunk_count': len(chunks), 'counts': counts}

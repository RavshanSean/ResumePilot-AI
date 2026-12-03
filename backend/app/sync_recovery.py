"""Explicit recovery of a completed job; no provider or credit calls."""
import os
from app.post_completion import synchronize_completed


def recover_completed(user_id, request_id):
    if os.getenv('RESUMEPILOT_ENABLE_POST_COMPLETION') != '1':
        raise RuntimeError('Synchronization disabled.')
    synchronize_completed({'user_id': user_id, 'request_id': request_id})



def recover_page(*, limit=20, after=None):
    """Offline maintenance: one bounded page of completed staged jobs."""
    from app.auth import connection
    if os.getenv('RESUMEPILOT_ENABLE_POST_COMPLETION') != '1':
        raise RuntimeError('Synchronization disabled.')
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError('Invalid recovery limit.')
    if after is not None and (not isinstance(after, (tuple, list)) or len(after) != 2 or not all(isinstance(v, str) for v in after)):
        raise ValueError('Invalid recovery cursor.')
    query = "SELECT b.user_id,b.request_id FROM analysis_batches b WHERE b.state='completed' AND EXISTS (SELECT 1 FROM analysis_job_inputs i WHERE i.user_id=b.user_id AND i.request_id=b.request_id)"
    params = []
    if after is not None:
        query += ' AND (b.user_id > ? OR (b.user_id = ? AND b.request_id > ?))'
        params.extend((after[0], after[0], after[1]))
    with connection() as db:
        rows = db.execute(query + ' ORDER BY b.user_id,b.request_id LIMIT ?', (*params, limit + 1)).fetchall()
    succeeded = failed = 0
    for uid, rid in rows[:limit]:
        try:
            recover_completed(uid, rid)
        except Exception:
            failed += 1
        else:
            succeeded += 1
    return {'succeeded': succeeded, 'failed': failed,
            'next_cursor': list(rows[limit-1]) if len(rows) > limit else None}

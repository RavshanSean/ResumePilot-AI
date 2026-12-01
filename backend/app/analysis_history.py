"""Owner-scoped read-only history over the durable batch journal."""
import json
from app.auth import connection


def list_history(user_id, *, limit=50, before=None):
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError('Invalid page size.')
    args = [user_id]
    predicate = ''
    if before is not None:
        if not isinstance(before, (tuple, list)) or len(before) != 2 or type(before[0]) is not int or not isinstance(before[1], str):
            raise ValueError('Invalid cursor.')
        predicate = ' AND (completed_at < ? OR (completed_at = ? AND request_id < ?))'
        args.extend([before[0], before[0], before[1]])
    with connection() as db:
        rows = db.execute("SELECT request_id, created_at, completed_at FROM analysis_batches WHERE user_id=? AND state='completed' AND completed_at IS NOT NULL" + predicate + ' ORDER BY completed_at DESC, request_id DESC LIMIT ?', (*args, limit+1)).fetchall()
    items = [dict(row) for row in rows[:limit]]
    cursor = [items[-1]['completed_at'], items[-1]['request_id']] if len(rows)>limit else None
    return {'items': items, 'next_cursor': cursor}


def read_history(user_id, request_id):
    with connection() as db:
        row = db.execute("SELECT response_json FROM analysis_batches WHERE user_id=? AND request_id=? AND state='completed'", (user_id, request_id)).fetchone()
    if row is None or row[0] is None:
        raise LookupError('Analysis unavailable.')
    return json.loads(row[0])

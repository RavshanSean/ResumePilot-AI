"""Atomic fenced settlement for a fully successful staged batch."""
import json
import time
from app.auth import connection


def persist_success(claim, results, now=None):
    if not isinstance(results, list) or not all(isinstance(r, dict) for r in results):
        raise ValueError('Expected one result object per resume.')
    payload = json.dumps(results, allow_nan=False)
    uid, rid, token = (claim[k] for k in ('user_id', 'request_id', 'lease_token'))
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        now = int(time.time()) if now is None else int(now)
        row = db.execute('''SELECT 1 FROM analysis_jobs j JOIN analysis_batches b
            ON j.user_id=b.user_id AND j.request_id=b.request_id
            WHERE j.user_id=? AND j.request_id=? AND j.state='leased'
            AND j.lease_token=? AND j.lease_until>? AND b.state='processing' ''',
            (uid, rid, token, now)).fetchone()
        if row is None:
            return False
        positions = [r[0] for r in db.execute('SELECT position FROM analysis_job_inputs WHERE user_id=? AND request_id=? ORDER BY position', (uid,rid))]
        if not positions or positions != list(range(len(results))):
            raise ValueError('Results do not match staged inputs.')
        for position in positions:
            changed = db.execute("UPDATE credit_operations SET state='completed' WHERE user_id=? AND request_id=? AND state='reserved'", (uid, f'{rid}:{position}'))
            if changed.rowcount != 1:
                raise RuntimeError('Missing reserved credit.')
        db.execute("UPDATE analysis_batches SET state='completed',response_json=?,completed_at=? WHERE user_id=? AND request_id=?", (payload,now,uid,rid))
        db.execute("UPDATE analysis_jobs SET state='completed',lease_token=NULL,lease_until=NULL,updated_at=? WHERE user_id=? AND request_id=?", (now,uid,rid))
    return True

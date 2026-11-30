"""Atomic settlement of mixed outcomes; not yet wired into live worker."""
import json
import time
from app.auth import connection


def persist_outcomes(claim, outcomes):
    if type(outcomes) is not list or not outcomes:
        raise ValueError('Expected outcomes.')
    for item in outcomes:
        if type(item) is not dict or not (set(item) == {'result'} and type(item['result']) is dict or item == {'error': 'analysis_failed'}):
            raise ValueError('Invalid outcome.')
    payload = json.dumps(outcomes, allow_nan=False)
    uid, rid, token = (claim[k] for k in ('user_id', 'request_id', 'lease_token'))
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        now = int(time.time())
        row = db.execute('''SELECT 1 FROM analysis_jobs j JOIN analysis_batches b
            ON j.user_id=b.user_id AND j.request_id=b.request_id
            WHERE j.user_id=? AND j.request_id=? AND j.state='leased'
            AND j.lease_token=? AND j.lease_until>? AND b.state='processing' ''',
            (uid, rid, token, now)).fetchone()
        if row is None:
            return False
        positions = [r[0] for r in db.execute('SELECT position FROM analysis_job_inputs WHERE user_id=? AND request_id=? ORDER BY position', (uid,rid))]
        if positions != list(range(len(outcomes))):
            raise ValueError('Outcomes do not match inputs.')
        refunds = 0
        for position, item in enumerate(outcomes):
            failed = 'error' in item
            changed = db.execute("UPDATE credit_operations SET state=? WHERE user_id=? AND request_id=? AND state='reserved'", ('released' if failed else 'completed', uid, f'{rid}:{position}'))
            if changed.rowcount != 1:
                raise RuntimeError('Missing reserved credit.')
            refunds += int(failed)
        if refunds:
            changed = db.execute('UPDATE credit_accounts SET balance=balance+? WHERE user_id=?', (refunds, uid))
            if changed.rowcount != 1:
                raise RuntimeError('Missing credit account.')
        db.execute("UPDATE analysis_batches SET state='completed',response_json=?,completed_at=? WHERE user_id=? AND request_id=?", (payload,now,uid,rid))
        db.execute("UPDATE analysis_jobs SET state='completed',lease_token=NULL,lease_until=NULL,updated_at=? WHERE user_id=? AND request_id=?", (now,uid,rid))
    return True

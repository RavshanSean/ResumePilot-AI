"""Recover only abandoned staged jobs. Never reissue a provider request."""
import time
from app.auth import connection


def recover_abandoned_jobs(now=None, limit=100):
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError('Invalid recovery limit.')
    now = int(time.time()) if now is None else now
    if type(now) is not int:
        raise ValueError('Invalid timestamp.')
    interrupted = refunded = 0
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        rows = db.execute("""SELECT j.user_id,j.request_id FROM analysis_jobs j
            JOIN analysis_batches b ON b.user_id=j.user_id AND b.request_id=j.request_id
            JOIN analysis_job_requirements r ON r.user_id=j.user_id AND r.request_id=j.request_id
            WHERE b.state='processing' AND (
                (j.state='leased' AND j.lease_until<=?) OR
                (j.state='interrupted') OR
                (j.state='queued' AND (
                    NOT EXISTS(SELECT 1 FROM analysis_job_inputs i
                        WHERE i.user_id=j.user_id AND i.request_id=j.request_id)
                    OR EXISTS(SELECT 1 FROM analysis_job_inputs i
                        LEFT JOIN temporary_resume_files f ON f.file_id=i.file_id
                        WHERE i.user_id=j.user_id AND i.request_id=j.request_id
                        AND (f.file_id IS NULL OR f.user_id<>j.user_id OR f.expires_at<=?))
                )))
            ORDER BY j.updated_at,j.user_id,j.request_id LIMIT ?""",
            (now, now, limit)).fetchall()
        for row in rows:
            uid, rid = row['user_id'], row['request_id']
            # Exact reserved IDs. Never refund another request sharing a prefix.
            keys = tuple(f'{rid}:{n}' for n in range(30))
            marks = ','.join('?' for _ in keys)
            count = db.execute("UPDATE credit_operations SET state='released' WHERE user_id=? AND state='reserved' AND request_id IN (" + marks + ")", (uid, *keys)).rowcount
            if count:
                if db.execute('UPDATE credit_accounts SET balance=balance+? WHERE user_id=?', (count, uid)).rowcount != 1:
                    raise RuntimeError('Missing credit account.')
            db.execute("UPDATE analysis_batches SET state='interrupted' WHERE user_id=? AND request_id=? AND state='processing'", (uid, rid))
            db.execute("UPDATE analysis_jobs SET state='interrupted',lease_token=NULL,lease_until=NULL,updated_at=? WHERE user_id=? AND request_id=?", (now, uid, rid))
            # Release references only after the terminal transition. Normal
            # storage maintenance removes the bytes when their TTL expires.
            db.execute('DELETE FROM analysis_job_inputs WHERE user_id=? AND request_id=?', (uid, rid))
            db.execute('DELETE FROM analysis_job_requirements WHERE user_id=? AND request_id=?', (uid, rid))
            interrupted += 1
            refunded += count
    return {'interrupted': interrupted, 'refunded': refunded}

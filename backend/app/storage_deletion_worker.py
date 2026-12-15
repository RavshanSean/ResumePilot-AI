"""Durable private-storage deletion with transactional claims and bounded retries.

Do not start this worker until storage lifecycle migrations have been applied.
Each claim is committed before object deletion. The worker is not automatically
scheduled or enabled by importing this module.
"""
import secrets
import time
from app.auth import connection
from app.temporary_storage import storage_root, _path

LEASE_SECONDS = 120


def remove_file(file_id, backend):
    if backend == 'local':
        _path(storage_root(), file_id).unlink(missing_ok=True)
    elif backend == 's3':
        from app.object_storage import delete_object
        delete_object(file_id)
    else:
        raise ValueError('Unsupported storage backend')


def _claim_deletions(limit, now):
    """Atomically claim ready, unreferenced items; return a private claim token."""
    token = secrets.token_hex(24)
    with connection() as db:
        # SQLite serializes writers, and the current PostgreSQL adapter takes
        # the project-wide transaction advisory lock. The UPDATE is atomic.
        db.execute('BEGIN IMMEDIATE')
        rows = db.execute('''
            WITH ready AS (
              SELECT q.file_id FROM storage_deletion_queue q
              WHERE q.next_attempt_at <= ?
                AND (q.lease_until IS NULL OR q.lease_until <= ?)
                AND NOT EXISTS (
                    SELECT 1 FROM temporary_resume_files f
                    WHERE f.file_id=q.file_id
                )
              ORDER BY q.next_attempt_at, q.file_id LIMIT ?
            )
            UPDATE storage_deletion_queue
            SET claim_token=?, lease_until=?
            WHERE file_id IN (SELECT file_id FROM ready)
              AND (lease_until IS NULL OR lease_until <= ?)
            RETURNING file_id,storage_backend,attempts
        ''', (now, now, limit, token, now + LEASE_SECONDS, now)).fetchall()
    return token, rows


def process_deletions(limit=100, now=None):
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError('Invalid deletion limit')
    now = int(time.time()) if now is None else int(now)
    token, rows = _claim_deletions(limit, now)
    result = {'deleted': 0, 'retried': 0, 'skipped': 0}
    for row in rows:
        file_id = row['file_id']
        try:
            # Safety check in addition to the claim query. Never delete if
            # metadata currently identifies a live file with this ID.
            with connection() as db:
                exists = db.execute('SELECT 1 FROM temporary_resume_files WHERE file_id=?',
                                    (file_id,)).fetchone()
            if exists:
                raise RuntimeError('Live metadata prevents deletion')
            remove_file(file_id, row['storage_backend'])
        except Exception:
            delay = min(3600, 30 * (2 ** min(row['attempts'], 7)))
            with connection() as db:
                changed = db.execute('''
                    UPDATE storage_deletion_queue
                    SET attempts=attempts+1, next_attempt_at=?,
                        claim_token=NULL, lease_until=NULL
                    WHERE file_id=? AND claim_token=?
                ''', (now + delay, file_id, token)).rowcount
            if changed == 1:
                result['retried'] += 1
            else:
                result['skipped'] += 1
        else:
            with connection() as db:
                changed = db.execute('''
                    DELETE FROM storage_deletion_queue
                    WHERE file_id=? AND claim_token=?
                      AND NOT EXISTS (
                          SELECT 1 FROM temporary_resume_files
                          WHERE temporary_resume_files.file_id=storage_deletion_queue.file_id
                      )
                ''', (file_id, token)).rowcount
            if changed == 1:
                result['deleted'] += 1
            else:
                result['skipped'] += 1
    return result

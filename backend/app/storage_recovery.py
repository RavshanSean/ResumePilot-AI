"""Offline reconciliation. Stop all uploaders and workers before calling."""
import re
import stat
import time
from app.auth import connection
from app.temporary_storage import storage_root


def reconcile_orphans(*, maintenance_confirmed=False, dry_run=True, min_age_seconds=86400):
    if maintenance_confirmed is not True:
        raise ValueError('Stop all uploaders and workers before maintenance.')
    if type(min_age_seconds) is not int or min_age_seconds < 3600:
        raise ValueError('Minimum orphan age is one hour.')
    root = storage_root()
    cutoff = time.time() - min_age_seconds
    found = removed = failed = 0
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        for path in root.iterdir():
            if not re.fullmatch(r'[0-9a-f]{48}\.upload', path.name):
                continue
            try:
                info = path.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mtime > cutoff:
                    continue
                if db.execute('SELECT 1 FROM temporary_resume_files WHERE file_id=?', (path.stem,)).fetchone():
                    continue
                if db.execute('SELECT 1 FROM analysis_job_inputs WHERE file_id=?', (path.stem,)).fetchone():
                    continue
                found += 1
                if not dry_run:
                    path.unlink()
                    removed += 1
            except OSError:
                failed += 1
    return {'found': found, 'removed': removed, 'failed': failed}


import time
from app.auth import connection

def recovery_report(now=None):
    now = int(time.time()) if now is None else int(now)

    with connection() as db:
        pending = db.execute("""
            SELECT COUNT(*), COALESCE(SUM(byte_count),0)
            FROM storage_write_intents
        """).fetchone()

        stale = db.execute("""
            SELECT COUNT(*)
            FROM storage_write_intents
            WHERE created_at <= ?
        """, (now - 86400,)).fetchone()

        duplicates = db.execute("""
            SELECT COUNT(*) FROM (
                SELECT user_id,sha256,byte_count
                FROM saved_resumes
                GROUP BY user_id,sha256,byte_count
                HAVING COUNT(*) > 1
            ) duplicate_groups
        """).fetchone()

    return {
        "pending_writes": int(pending[0]),
        "pending_bytes": int(pending[1]),
        "stale_writes": int(stale[0]),
        "duplicate_groups": int(duplicates[0]),
    }

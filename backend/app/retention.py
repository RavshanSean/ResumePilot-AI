"""Offline retention planning. Never delete active jobs or billing records."""
import time
from app.auth import connection


def retention_plan(user_id, *, retention_days=90, limit=100, now=None):
    if type(retention_days) is not int or not 1 <= retention_days <= 3650:
        raise ValueError('Invalid retention period.')
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError('Invalid limit.')
    cutoff = (int(time.time()) if now is None else int(now)) - retention_days * 86400
    with connection() as db:
        rows = db.execute("SELECT request_id FROM analysis_batches WHERE user_id=? AND state='completed' AND completed_at IS NOT NULL AND completed_at<=? ORDER BY completed_at,request_id LIMIT ?", (user_id,cutoff,limit)).fetchall()
    return [row[0] for row in rows]


def purge_completed_history(user_id, request_id, *, confirm_offline=False):
    """Remove completed history and linked archives, not temporary files or backups."""
    if confirm_offline is not True:
        raise RuntimeError('Offline maintenance confirmation required.')
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        if isinstance(db, __import__('sqlite3').Connection):
            db.execute('PRAGMA secure_delete=ON')
        if not db.execute("SELECT 1 FROM analysis_batches WHERE user_id=? AND request_id=? AND state='completed'", (user_id,request_id)).fetchone():
            return False
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'saved_job_originals' in tables:
            db.execute('DELETE FROM saved_resumes WHERE user_id=? AND file_id IN (SELECT file_id FROM saved_job_originals WHERE user_id=? AND request_id=?)', (user_id,user_id,request_id))
        db.execute("DELETE FROM analysis_batches WHERE user_id=? AND request_id=? AND state='completed'", (user_id,request_id))
    return True

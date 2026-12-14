"""Explicit, idempotent archival of completed job originals."""
import hashlib
import secrets
import time
from app.auth import connection
from app.saved_resumes import enabled
from app.temporary_storage import read_resume, _validate



def _postgres_runtime():
    import os
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"


def initialize_deletion_guard(db):
    if _postgres_runtime():
        return
    if not _postgres_runtime():
        db.execute("""CREATE TABLE IF NOT EXISTS deleted_job_originals (
            user_id TEXT NOT NULL, request_id TEXT NOT NULL, position INTEGER NOT NULL,
            PRIMARY KEY(user_id,request_id,position),
            FOREIGN KEY(user_id,request_id) REFERENCES analysis_batches(user_id,request_id) ON DELETE CASCADE)""")
    if not _postgres_runtime():
        db.execute("""CREATE TRIGGER IF NOT EXISTS remember_original_deletion
            BEFORE DELETE ON saved_resumes BEGIN
            INSERT OR IGNORE INTO deleted_job_originals
            SELECT user_id,request_id,position FROM saved_job_originals WHERE file_id=OLD.file_id;
            END""")


def sync_originals(user_id, request_id):
    enabled()
    with connection() as db:
        if not _postgres_runtime():
            db.execute('''CREATE TABLE IF NOT EXISTS saved_job_originals (
                user_id TEXT NOT NULL, request_id TEXT NOT NULL, position INTEGER NOT NULL,
                file_id TEXT NOT NULL UNIQUE,
                PRIMARY KEY(user_id,request_id,position),
                FOREIGN KEY(user_id,request_id) REFERENCES analysis_batches(user_id,request_id) ON DELETE CASCADE,
                FOREIGN KEY(file_id) REFERENCES saved_resumes(file_id) ON DELETE CASCADE)''')
        initialize_deletion_guard(db)
        if not db.execute("SELECT 1 FROM analysis_batches WHERE user_id=? AND request_id=? AND state='completed'", (user_id,request_id)).fetchone():
            raise LookupError('Completed job unavailable.')
        rows = db.execute('SELECT position,file_id FROM analysis_job_inputs WHERE user_id=? AND request_id=? ORDER BY position', (user_id,request_id)).fetchall()
    if not rows:
        raise LookupError('Original manifest unavailable.')
    added = 0
    for position, source in rows:
        with connection() as db:
            if db.execute('SELECT 1 FROM saved_job_originals WHERE user_id=? AND request_id=? AND position=? UNION ALL SELECT 1 FROM deleted_job_originals WHERE user_id=? AND request_id=? AND position=?', (user_id,request_id,position,user_id,request_id,position)).fetchone():
                continue
        name, data = read_resume(user_id, source)
        _validate(name,data,1)
        with connection() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM saved_job_originals WHERE user_id=? AND request_id=? AND position=? UNION ALL SELECT 1 FROM deleted_job_originals WHERE user_id=? AND request_id=? AND position=?', (user_id,request_id,position,user_id,request_id,position)).fetchone():
                continue
            if not db.execute("SELECT 1 FROM analysis_batches WHERE user_id=? AND request_id=? AND state='completed'", (user_id,request_id)).fetchone():
                raise LookupError('Completed job unavailable.')
            count, size = db.execute('SELECT COUNT(*),COALESCE(SUM(byte_count),0) FROM saved_resumes WHERE user_id=?',(user_id,)).fetchone()
            if count >= 20000 or size+len(data)>20*1024**3:
                raise ValueError('Saved resume quota exceeded.')
            fid = secrets.token_hex(24)
            db.execute('INSERT INTO saved_resumes VALUES (?,?,?,?,?,?,?)',(fid,user_id,name,data,hashlib.sha256(data).hexdigest(),len(data),int(time.time())))
            db.execute('INSERT INTO saved_job_originals VALUES (?,?,?,?)',(user_id,request_id,position,fid))
            added += 1
    return added

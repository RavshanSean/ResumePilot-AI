"""Opt-in persistent originals, stored transactionally in the private database.
Requires encrypted database volume for production. No HTTP exposure yet.
"""
import hashlib
import os
import secrets
import time
from app.auth import connection
from app.temporary_storage import _validate, read_resume



def _postgres_runtime():
    import os
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"


def initialize_saved_resumes():
    if _postgres_runtime():
        return
    with connection() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS saved_resumes (
            file_id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
            filename TEXT NOT NULL, data BLOB NOT NULL, sha256 TEXT NOT NULL,
            byte_count INTEGER NOT NULL, created_at INTEGER NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE)''')
        db.execute('CREATE INDEX IF NOT EXISTS saved_resumes_owner ON saved_resumes(user_id,file_id)')


def enabled():
    if os.getenv('RESUMEPILOT_ENABLE_SAVED_RESUMES') != '1':
        raise RuntimeError('Saved resumes disabled.')
    initialize_saved_resumes()



def saved_storage_backend():
    mode = os.getenv("RESUMEPILOT_SAVED_STORAGE_BACKEND", "database")
    if mode not in ("database", "s3"):
        raise RuntimeError("Invalid saved storage backend.")
    return mode


def prepare_saved_original(fid, data):
    """Stage S3 outside any caller-held database transaction.

    The committed write intent survives failed uploads and rolled-back metadata
    transactions. A verified offline reconciler handles abandoned objects.
    """
    if saved_storage_backend() != "s3" or not _postgres_runtime():
        return False

    from app.persistent_objects import object_key, put_original
    object_key(fid)  # Reject invalid object IDs before recording an intent.
    if not isinstance(data, bytes) or not 0 < len(data) <= 10 * 1024 * 1024:
        raise ValueError("Invalid saved original.")

    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "INSERT INTO storage_write_intents "
            "(file_id,namespace,byte_count,created_at) "
            "VALUES (?,?,?,?)",
            (fid, "saved", len(data), int(time.time())),
        )

    # Do not erase a committed intent after a storage failure: the server may
    # have received the object even when the client saw a network exception.
    put_original(fid, data)
    return True


def insert_saved_original(db, fid, user_id, filename, data, *, prepared=False):
    """Shared insertion path for manual and automatic archival."""
    _validate(filename, data, 1)

    count, size = db.execute(
        "SELECT COUNT(*), COALESCE(SUM(byte_count),0) "
        "FROM saved_resumes WHERE user_id=?",
        (user_id,)
    ).fetchone()

    if count >= 20000 or size + len(data) > 20 * 1024**3:
        raise ValueError("Saved resume quota exceeded.")

    # Keep the existing transactional database implementation
    # until the persistent S3 lifecycle is verified.
    mode = saved_storage_backend()

    if mode == "s3":
        if _postgres_runtime():
            if not prepared:
                raise RuntimeError("Persistent S3 write must be staged before DB transaction.")
            digest = hashlib.sha256(data).hexdigest()
        else:
            # Preserve existing SQLite test and development behavior.
            from app.persistent_objects import put_original
            digest = put_original(fid, data)

        db.execute(
            "INSERT INTO saved_resumes "
            "(file_id,user_id,filename,data,sha256,"
            "byte_count,created_at,storage_backend) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (
                fid, user_id, filename, b"",
                digest, len(data), int(time.time()), "s3"
            )
        )
        if prepared:
            removed = db.execute(
                "DELETE FROM storage_write_intents "
                "WHERE namespace=? AND file_id=?",
                ("saved", fid),
            ).rowcount
            if removed != 1:
                raise RuntimeError("Persistent S3 write intent missing.")
        return

    db.execute(
        "INSERT INTO saved_resumes "
        "(file_id,user_id,filename,data,sha256,byte_count,created_at) "
        "VALUES (?,?,?,?,?,?,?)",
        (
            fid, user_id, filename, data,
            hashlib.sha256(data).hexdigest(),
            len(data), int(time.time())
        )
    )


def save_resume(user_id, filename, data):
    enabled()
    _validate(filename, data, 1)
    fid = secrets.token_hex(24)
    prepared = prepare_saved_original(fid, data)
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        insert_saved_original(db, fid, user_id, filename, data, prepared=prepared)
    return fid


def save_from_temporary(user_id, file_id):
    enabled()
    name, data = read_resume(user_id, file_id)
    return save_resume(user_id, name, data)


def read_saved_resume(user_id, file_id):
    enabled()

    with connection() as db:
        columns = {
            row["name"]
            for row in db.execute(
                "PRAGMA table_info(saved_resumes)"
            ).fetchall()
        }

        location = (
            "storage_backend"
            if "storage_backend" in columns
            else "'database' AS storage_backend"
        )

        row = db.execute(
            "SELECT filename,data,sha256,byte_count,"
            + location +
            " FROM saved_resumes WHERE user_id=? AND file_id=?",
            (user_id, file_id)
        ).fetchone()

    if row is None:
        raise FileNotFoundError("Saved resume unavailable.")

    name, data, digest, size, mode = row

    if mode == "s3":
        from app.persistent_objects import read_original
        return name, read_original(file_id, size, digest)

    if mode != "database":
        raise RuntimeError("Unknown saved storage location.")

    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise OSError("Saved resume integrity check failed.")

    return name, data


def list_saved_resumes(user_id, *, after='', limit=100):
    enabled()
    if type(limit) is not int or not 1 <= limit <= 200 or not isinstance(after,str):
        raise ValueError('Invalid pagination.')
    with connection() as db:
        rows = db.execute('SELECT file_id,filename,byte_count,created_at FROM saved_resumes WHERE user_id=? AND file_id>? ORDER BY file_id LIMIT ?', (user_id,after,limit)).fetchall()
    return [dict(row) for row in rows]


def delete_saved_resume(user_id, file_id):
    enabled()
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='saved_job_originals'").fetchone():
            from app.original_sync import initialize_deletion_guard
            initialize_deletion_guard(db)
        if isinstance(db, __import__('sqlite3').Connection):
            db.execute('PRAGMA secure_delete=ON')
        return db.execute('DELETE FROM saved_resumes WHERE user_id=? AND file_id=?', (user_id,file_id)).rowcount == 1

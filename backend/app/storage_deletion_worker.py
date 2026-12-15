"""Durable private storage deletion processing."""

import time
from app.auth import connection
from app.temporary_storage import storage_root, _path


def remove_file(file_id, backend):
    if backend == "local":
        _path(storage_root(), file_id).unlink(missing_ok=True)
    elif backend == "s3":
        from app.object_storage import delete_object
        delete_object(file_id)
    else:
        raise ValueError("Unsupported storage backend")


def process_deletions(limit=100, now=None):
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError("Invalid deletion limit")

    now = int(time.time()) if now is None else int(now)

    with connection() as db:
        rows = db.execute(
            """SELECT file_id, storage_backend, attempts
               FROM storage_deletion_queue
               WHERE next_attempt_at <= ?
               ORDER BY next_attempt_at, file_id
               LIMIT ?""",
            (now, limit),
        ).fetchall()

    result = {"deleted": 0, "retried": 0}

    for row in rows:
        fid = row["file_id"]

        with connection() as db:
            if db.execute(
                "SELECT 1 FROM temporary_resume_files WHERE file_id=?",
                (fid,),
            ).fetchone():
                raise RuntimeError("Deletion references an active file")

        try:
            remove_file(fid, row["storage_backend"])
        except Exception:
            delay = min(3600, 30 * 2 ** min(row["attempts"], 7))

            with connection() as db:
                db.execute(
                    """UPDATE storage_deletion_queue
                       SET attempts=attempts+1,
                           next_attempt_at=?
                       WHERE file_id=? AND attempts=?""",
                    (now + delay, fid, row["attempts"]),
                )

            result["retried"] += 1
        else:
            with connection() as db:
                db.execute(
                    "DELETE FROM storage_deletion_queue WHERE file_id=?",
                    (fid,),
                )

            result["deleted"] += 1

    return result

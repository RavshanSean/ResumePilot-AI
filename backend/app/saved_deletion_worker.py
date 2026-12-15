"""Retry durable deletion of unreferenced persistent originals."""

import time

from app.auth import connection
from app.persistent_objects import delete_original


def process_saved_deletions(limit=10, now=None):
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid deletion limit.")

    now = int(time.time()) if now is None else int(now)

    result = {"deleted": 0, "retried": 0}

    with connection() as db:
        rows = db.execute("""
            SELECT q.file_id
            FROM saved_storage_deletions q
            WHERE q.next_attempt_at <= ?
            AND NOT EXISTS (
                SELECT 1 FROM saved_resumes s
                WHERE s.file_id=q.file_id
            )
            ORDER BY q.next_attempt_at, q.file_id
            LIMIT ?
        """, (now, limit)).fetchall()

    for item in rows:
        fid = item["file_id"]

        with connection() as db:
            db.execute("BEGIN IMMEDIATE")

            row = db.execute("""
                SELECT q.attempts
                FROM saved_storage_deletions q
                WHERE q.file_id=?
                AND q.next_attempt_at<=?
                AND NOT EXISTS (
                    SELECT 1 FROM saved_resumes s
                    WHERE s.file_id=q.file_id
                )
            """, (fid, now)).fetchone()

            if row is None:
                continue

            try:
                delete_original(fid)
            except Exception:
                delay = min(
                    3600,
                    30 * 2 ** min(row["attempts"], 7)
                )

                db.execute("""
                    UPDATE saved_storage_deletions
                    SET attempts=attempts+1,
                        next_attempt_at=?
                    WHERE file_id=?
                """, (now + delay, fid))

                result["retried"] += 1
            else:
                db.execute("""
                    DELETE FROM saved_storage_deletions
                    WHERE file_id=?
                """, (fid,))

                result["deleted"] += 1

    return result

"""Configurable temporary resume storage limits."""

import os


def positive_limit(name, default):
    value = os.getenv(name, str(default))

    if not value.isascii() or not value.isdecimal():
        raise RuntimeError("Invalid storage limit: " + name)

    if len(value) > 15 or int(value) <= 0:
        raise RuntimeError("Invalid storage limit: " + name)

    return int(value)


def enforce_quota(db, user_id, incoming_bytes):
    user_limit = positive_limit(
        "RESUMEPILOT_TEMP_USER_BYTES", 25 * 1024**3
    )
    global_limit = positive_limit(
        "RESUMEPILOT_TEMP_GLOBAL_BYTES", 50 * 1024**3
    )
    file_limit = positive_limit(
        "RESUMEPILOT_TEMP_USER_FILES", 5000
    )

    count, size = db.execute(
        """SELECT COUNT(*), COALESCE(SUM(byte_count),0)
           FROM temporary_resume_files WHERE user_id=?""",
        (user_id,),
    ).fetchone()

    total = db.execute(
        """SELECT COALESCE(SUM(byte_count),0)
           FROM temporary_resume_files"""
    ).fetchone()[0]

    if count >= file_limit:
        raise ValueError("Temporary file quota exceeded.")

    if size + incoming_bytes > user_limit:
        raise ValueError("Account storage quota exceeded.")

    if total + incoming_bytes > global_limit:
        raise ValueError("Application storage quota exceeded.")

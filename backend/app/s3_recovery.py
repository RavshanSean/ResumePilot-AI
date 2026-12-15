"""Offline S3 reconciliation for temporary and saved resumes."""

import re
import time

from app.auth import connection
from app.object_storage import client, bucket

FILE_ID = re.compile(r"[0-9a-f]{48}")

NAMESPACES = {
    "temporary": "temporary_resume_files",
    "saved": "saved_resumes",
}


def reconcile_s3(
    *,
    maintenance_confirmed=False,
    dry_run=True,
    min_age_seconds=86400,
):
    if maintenance_confirmed is not True:
        raise ValueError(
            "Stop all uploaders and workers before reconciliation."
        )

    if type(min_age_seconds) is not int or min_age_seconds < 86400:
        raise ValueError("Minimum recovery age is 24 hours.")

    cutoff = int(time.time()) - min_age_seconds

    result = {
        "scanned": 0,
        "protected": 0,
        "recent": 0,
        "orphans": 0,
        "removed": 0,
    }

    service = client()

    for namespace, table in NAMESPACES.items():
        prefix = namespace + "/"

        pages = service.get_paginator(
            "list_objects_v2"
        ).paginate(
            Bucket=bucket(),
            Prefix=prefix,
            PaginationConfig={"PageSize": 100},
        )

        for page in pages:
            for item in page.get("Contents", []):
                key = item["Key"]
                fid = key.removeprefix(prefix)

                if not FILE_ID.fullmatch(fid):
                    continue

                result["scanned"] += 1

                if item["LastModified"].timestamp() > cutoff:
                    result["recent"] += 1
                    continue

                with connection() as db:
                    db.execute("BEGIN IMMEDIATE")

                    live = db.execute(
                        f"SELECT 1 FROM {table} WHERE file_id=?",
                        (fid,),
                    ).fetchone()

                    if live:
                        result["protected"] += 1
                        continue

                    intent = db.execute(
                        """SELECT created_at
                        FROM storage_write_intents
                        WHERE namespace=? AND file_id=?""",
                        (namespace, fid),
                    ).fetchone()

                    if intent and intent[0] > cutoff:
                        result["protected"] += 1
                        continue

                    result["orphans"] += 1

                    if not dry_run:
                        service.delete_object(
                            Bucket=bucket(),
                            Key=key,
                        )

                        db.execute(
                            """DELETE FROM storage_write_intents
                            WHERE namespace=? AND file_id=?""",
                            (namespace, fid),
                        )

                        result["removed"] += 1

    return result

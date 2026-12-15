"""Read-only inventory. Never deletes or repairs objects automatically."""
import re
import time
from app.auth import connection
from app.temporary_storage import storage_root

ID = re.compile(r"[0-9a-f]{48}")


def snapshot():
    with connection() as db:
        live = db.execute("SELECT storage_backend, COUNT(*), COALESCE(SUM(byte_count),0) FROM temporary_resume_files GROUP BY storage_backend").fetchall()
        pending = db.execute("SELECT COUNT(*), COALESCE(MAX(attempts),0), MIN(created_at) FROM storage_deletion_queue").fetchone()
    return {"live": {r[0]: {"files": r[1], "bytes": r[2]} for r in live}, "pending_deletions": pending[0], "max_attempts": pending[1], "oldest_pending": pending[2]}


def classify(file_id, backend):
    with connection() as db:
        if db.execute("SELECT 1 FROM temporary_resume_files WHERE file_id=? AND storage_backend=?", (file_id,backend)).fetchone():
            return "live"
        if db.execute("SELECT 1 FROM storage_deletion_queue WHERE file_id=? AND storage_backend=?", (file_id,backend)).fetchone():
            return "pending"
    return "unreferenced"


def inventory(backend, limit=1000, now=None):
    if backend not in ("local", "s3") or type(limit) is not int or not 1 <= limit <= 10000:
        raise ValueError("Invalid inventory parameters")
    now = int(time.time()) if now is None else now
    if backend == "local":
        def entries():
            for p in storage_root().iterdir():
                if p.is_symlink() or not p.is_file() or p.suffix != ".upload":
                    continue
                try:
                    yield p.stem, p.stat().st_mtime
                except FileNotFoundError:
                    continue
    else:
        from app.object_storage import client, bucket
        def entries():
            for page in client().get_paginator("list_objects_v2").paginate(Bucket=bucket(), Prefix="temporary/", PaginationConfig={"PageSize":100}):
                for item in page.get("Contents", []):
                    yield item["Key"].removeprefix("temporary/"), item["LastModified"].timestamp()
    result = {"scanned":0,"live":0,"pending":0,"orphan_candidates":0,"recent_unreferenced":0,"truncated":False}
    for fid, modified in entries():
        if result["scanned"] >= limit:
            result["truncated"] = True
            break
        result["scanned"] += 1
        if not ID.fullmatch(fid):
            continue
        state = classify(fid, backend)
        if state == "unreferenced":
            state = "orphan_candidates" if modified <= now-86400 else "recent_unreferenced"
        result[state] += 1
    return result

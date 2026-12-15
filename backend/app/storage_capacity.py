"""Read-only aggregate storage capacity and deletion backlog reporting."""
import shutil
from app.auth import connection
from app.temporary_storage import storage_root


def capacity_report():
    with connection() as db:
        temporary = db.execute("SELECT COUNT(*), COALESCE(SUM(byte_count),0) FROM temporary_resume_files").fetchone()
        saved = db.execute("SELECT COUNT(*), COALESCE(SUM(byte_count),0) FROM saved_resumes").fetchone()
        pending = db.execute("SELECT COUNT(*), COALESCE(MAX(attempts),0) FROM storage_deletion_queue").fetchone()
    disk = shutil.disk_usage(storage_root())
    return {
        "temporary_files": int(temporary[0]),
        "temporary_bytes": int(temporary[1]),
        "saved_files": int(saved[0]),
        "saved_bytes": int(saved[1]),
        "pending_deletions": int(pending[0]),
        "maximum_deletion_attempts": int(pending[1]),
        "local_disk_total": disk.total,
        "local_disk_free": disk.free,
    }


def main():
    import json
    print(json.dumps(capacity_report(), indent=2))


if __name__ == "__main__":
    main()

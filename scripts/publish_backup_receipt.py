"""Publish encrypted backup metadata without exposing archive contents."""
import json
import os
import stat
import shutil
import tempfile
from pathlib import Path

root = Path("/var/lib/resumepilot-backup/archives")
target = Path("/var/lib/resumepilot-backup-status")

def main():
    archives = []
    for path in root.glob("resumepilot-auto-*.tar.gpg"):
        info = path.lstat()
        if stat.S_ISREG(info.st_mode) and info.st_size > 0:
            archives.append(info)

    if not archives:
        raise RuntimeError("No encrypted backup archive found")

    latest = max(archives, key=lambda item: item.st_mtime)
    usage = shutil.disk_usage(root)
    receipt = {
        "created_at": int(latest.st_mtime),
        "bytes": latest.st_size,
        "free_percent": int(100 * usage.free / usage.total),
    }

    with tempfile.NamedTemporaryFile(
        mode="w", dir=target, delete=False
    ) as handle:
        json.dump(receipt, handle)
        temporary = handle.name

    os.chmod(temporary, 0o644)
    os.replace(temporary, target / "latest.json")
    print("BACKUP STATUS RECEIPT UPDATED")

if __name__ == "__main__":
    main()

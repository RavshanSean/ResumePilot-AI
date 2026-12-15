"""Bounded local storage admission."""

import shutil

from app.storage_limits import positive_limit
from app.temporary_storage import storage_root


def enforce_local_capacity(incoming_bytes):
    if type(incoming_bytes) is not int or incoming_bytes <= 0:
        raise ValueError("Invalid incoming storage size.")

    disk = shutil.disk_usage(storage_root())

    reserve = positive_limit(
        "RESUMEPILOT_STORAGE_MIN_FREE_BYTES",
        1024**3
    )

    if disk.free - incoming_bytes < reserve:
        raise OSError("Insufficient private storage capacity.")

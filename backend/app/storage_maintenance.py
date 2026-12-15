"""Opt-in private storage maintenance process."""

import logging
import os
import time

from app.temporary_storage import cleanup_expired
from app.storage_deletion_worker import process_deletions

logger = logging.getLogger("storage-maintenance")


def run_once():
    if os.getenv("RESUMEPILOT_STORAGE_LIFECYCLE") != "1":
        raise RuntimeError("Storage lifecycle disabled.")

    expired = cleanup_expired(limit=100)

    result = process_deletions(limit=10)

    return {
        "expired": expired,
        **result,
    }


def main():
    if os.getenv("RESUMEPILOT_STORAGE_LIFECYCLE") != "1":
        raise RuntimeError("Storage lifecycle disabled.")

    logging.basicConfig(level=logging.INFO)

    while True:
        try:
            logger.info("Storage maintenance: %s", maintenance_cycle())
        except Exception:
            logger.error("Storage maintenance failed; retry scheduled")

        time.sleep(30)





import logging
import os
import time

from app.temporary_storage import cleanup_expired
from app.storage_deletion_worker import process_deletions
from app.saved_deletion_worker import process_saved_deletions
from app.storage_recovery import recovery_report

def maintenance_cycle():
    if os.getenv("RESUMEPILOT_STORAGE_LIFECYCLE") != "1":
        raise RuntimeError("Storage lifecycle disabled.")
    return {
        "expired": cleanup_expired(limit=100),
        "temporary_deletions": process_deletions(limit=10),
        "saved_deletions": process_saved_deletions(limit=10),
        "recovery": recovery_report(),
    }


if __name__ == "__main__":
    main()

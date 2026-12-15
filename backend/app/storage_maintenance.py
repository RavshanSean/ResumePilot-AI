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
            logger.info("Storage maintenance: %s", run_once())
        except Exception:
            logger.error("Storage maintenance failed; retry scheduled")

        time.sleep(30)


if __name__ == "__main__":
    main()

"""Private support ticket retention utility."""
import argparse
import os
import sqlite3
import time
from pathlib import Path


def purge(db, cutoff, apply=False):
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("BEGIN IMMEDIATE")

    count = db.execute("""
        SELECT COUNT(*) FROM support_tickets
        WHERE status='Closed' AND updated_at<?
    """, (cutoff,)).fetchone()[0]

    if apply:
        db.execute("""
            DELETE FROM support_tickets
            WHERE status='Closed' AND updated_at<?
        """, (cutoff,))
        db.commit()
    else:
        db.rollback()

    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--days", type=int, default=90)
    args = parser.parse_args()

    if not 30 <= args.days <= 365:
        parser.error("Retention must be between 30 and 365 days.")

    path = Path(os.environ["RESUMEPILOT_DATABASE"])
    cutoff = int(time.time()) - args.days * 86400

    with sqlite3.connect(
        path.resolve().as_uri()+"?mode=rw",
        uri=True, timeout=10
    ) as db:
        count = purge(db, cutoff, args.apply)

    print("Mode:", "DELETE" if args.apply else "PREVIEW")
    print("Eligible closed tickets:", count)


if __name__ == "__main__":
    main()

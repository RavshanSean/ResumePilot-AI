"""PostgreSQL credit ledger with atomic reservations."""

import time

from app.postgres_connection import postgres_connection


def balance(user_id):
    with postgres_connection() as db:
        row = db.execute(
            "SELECT balance FROM credit_accounts WHERE user_id=%s",
            (user_id,)
        ).fetchone()

        if row is None:
            raise LookupError("Credit account unavailable.")

        return row["balance"]


def reserve(user_id, request_id):
    if not request_id or len(request_id) > 128:
        raise ValueError("Invalid request identifier.")

    with postgres_connection(write=True) as db:
        existing = db.execute(
            """SELECT state FROM credit_operations
               WHERE user_id=%s AND request_id=%s""",
            (user_id, request_id)
        ).fetchone()

        if existing:
            raise ValueError("Duplicate reservation.")

        changed = db.execute(
            """UPDATE credit_accounts
               SET balance=balance-1
               WHERE user_id=%s AND balance>=1
               RETURNING balance""",
            (user_id,)
        ).fetchone()

        if changed is None:
            raise ValueError("Insufficient credits.")

        db.execute(
            """INSERT INTO credit_operations
               (user_id,request_id,state,created_at)
               VALUES (%s,%s,'reserved',%s)""",
            (user_id, request_id, int(time.time()))
        )

        return changed["balance"]


def finish(user_id, request_id, successful):
    with postgres_connection(write=True) as db:
        changed = db.execute(
            """UPDATE credit_operations SET state=%s
               WHERE user_id=%s AND request_id=%s
               AND state='reserved'
               RETURNING request_id""",
            (
                "completed" if successful else "released",
                user_id, request_id
            )
        ).fetchone()

        if changed is None:
            return False

        if not successful:
            db.execute(
                """UPDATE credit_accounts
                   SET balance=balance+1
                   WHERE user_id=%s""",
                (user_id,)
            )

        return True

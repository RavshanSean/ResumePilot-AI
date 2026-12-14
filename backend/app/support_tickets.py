"""Private customer support ticket storage."""
import secrets
import time

from app.auth import connection

STATUSES = ("Open", "In Progress", "Resolved", "Closed")
PRIORITIES = ("Low", "Normal", "High", "Urgent")



def _postgres_runtime():
    import os
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"


def initialize(db):
    if not _postgres_runtime():
        db.execute("""
            CREATE TABLE IF NOT EXISTS support_tickets (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                email TEXT NOT NULL,
                category TEXT NOT NULL,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Open'
                    CHECK(status IN (
                        'Open','In Progress','Resolved','Closed'
                    )),
                priority TEXT NOT NULL DEFAULT 'Normal'
                    CHECK(priority IN (
                        'Low','Normal','High','Urgent'
                    )),
                delivery TEXT NOT NULL DEFAULT 'pending',
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL
            )
        """)
    if not _postgres_runtime():
        db.execute("""
            CREATE INDEX IF NOT EXISTS support_ticket_status_idx
            ON support_tickets(status, created_at)
        """)
    if not _postgres_runtime():
        db.execute("""
            CREATE TABLE IF NOT EXISTS support_ticket_events (
                id TEXT PRIMARY KEY,
                ticket_id TEXT NOT NULL,
                action TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                FOREIGN KEY(ticket_id)
                    REFERENCES support_tickets(id)
                    ON DELETE CASCADE
            )
        """)


def create_ticket(user, category, subject, message):
    ticket_id = secrets.token_hex(16)
    now = int(time.time())

    with connection() as db:
        initialize(db)
        db.execute("""
            INSERT INTO support_tickets (
                id,user_id,email,category,subject,message,
                created_at,updated_at
            ) VALUES (?,?,?,?,?,?,?,?)
        """, (
            ticket_id, user["id"], user["email"],
            category, subject, message, now, now
        ))
        db.execute("""
            INSERT INTO support_ticket_events
            VALUES (?,?,?,?,?)
        """, (
            secrets.token_hex(16), ticket_id,
            "created", "Customer submitted ticket", now
        ))

    return ticket_id


def set_delivery(ticket_id, outcome):
    if outcome not in ("accepted", "failed"):
        raise ValueError("Invalid delivery outcome")

    now = int(time.time())

    with connection() as db:
        db.execute("""
            UPDATE support_tickets
            SET delivery=?, updated_at=?
            WHERE id=?
        """, (outcome, now, ticket_id))

        db.execute("""
            INSERT INTO support_ticket_events
            VALUES (?,?,?,?,?)
        """, (
            secrets.token_hex(16), ticket_id,
            "delivery", outcome, now
        ))

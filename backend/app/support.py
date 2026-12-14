"""Authenticated customer support delivery."""

import json
import os
import sqlite3
import time
import urllib.request

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth import current_user, database_path
from app.runtime_database import postgres_runtime, service_connection
from app.operational_metrics import record
from app.diagnostics import capture
from app.support_tickets import create_ticket, set_delivery

router = APIRouter(prefix="/api/support", tags=["support"])

DAILY_USER_LIMIT = 3
MONTHLY_APP_LIMIT = 150

class SupportRequest(BaseModel):
    category: Literal[
        "Technical problem",
        "Payment or billing",
        "Missing credits",
        "Account issue",
        "Resume analysis issue",
        "Feature suggestion",
        "Other",
    ]
    subject: str = Field(min_length=1, max_length=150)
    message: str = Field(min_length=1, max_length=3000)


def reserve_request(user_id):
    now = int(time.time())
    with service_connection(database_path(), timeout=10) as db:
        if not postgres_runtime():
            db.execute("""
                CREATE TABLE IF NOT EXISTS support_attempts (
                    id INTEGER PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                )
            """)

        db.execute("BEGIN IMMEDIATE")

        db.execute(
            "DELETE FROM support_attempts WHERE created_at < ?",
            (now - 31 * 86400,),
        )

        daily = db.execute(
            """SELECT COUNT(*) FROM support_attempts
               WHERE user_id = ? AND created_at >= ?""",
            (user_id, now - 86400),
        ).fetchone()[0]

        monthly = db.execute(
            """SELECT COUNT(*) FROM support_attempts
               WHERE created_at >= ?""",
            (now - 31 * 86400,),
        ).fetchone()[0]

        if daily >= DAILY_USER_LIMIT:
            raise HTTPException(
                429, "Daily support request limit reached."
            )

        if monthly >= MONTHLY_APP_LIMIT:
            raise HTTPException(
                429, "Support delivery limit reached."
            )

        db.execute(
            """INSERT INTO support_attempts
               (user_id, created_at) VALUES (?, ?)""",
            (user_id, now),
        )




def deliver_email(payload):
    request = urllib.request.Request(
        "https://api.emailjs.com/api/v1.0/email/send",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=15) as response:
        if response.status != 200:
            raise RuntimeError("Email delivery failed.")


@router.post("/requests")
def submit_support(
    body: SupportRequest,
    user=Depends(current_user),
):
    subject = body.subject.strip()
    message = body.message.strip()

    if not subject or not message:
        raise HTTPException(400, "Subject and message are required.")

    if "\r" in subject or "\n" in subject:
        raise HTTPException(400, "Invalid subject.")

    config = {
        "service_id": os.getenv("EMAILJS_SERVICE_ID"),
        "template_id": os.getenv("EMAILJS_TEMPLATE_ID"),
        "user_id": os.getenv("EMAILJS_PUBLIC_KEY"),
        "accessToken": os.getenv("EMAILJS_PRIVATE_KEY"),
    }

    if not all(config.values()):
        raise HTTPException(503, "Support is temporarily unavailable.")

    reserve_request(user["id"])
    ticket_id = create_ticket(
        user, body.category, subject, message
    )

    payload = {
        **config,
        "template_params": {
            "customer_email": user["email"],
            "user_id": user["id"],
            "category": body.category,
            "subject": subject,
            "message": message,
        },
    }

    try:
        deliver_email(payload)
    except Exception as exc:
        capture(exc, "support_delivery")
        set_delivery(ticket_id, "failed")
        record("support", "failed")
        raise HTTPException(
            502, "Unable to deliver support request."
        ) from None

    set_delivery(ticket_id, "accepted")
    record("support", "accepted")
    return {"status": "received"}

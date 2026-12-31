"""Single-use email verification and password recovery."""

import os
import secrets
import time
from app.support import deliver_email

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth import (
    connection,
    current_user,
    hash_password,
    normalized_email,
    token_digest,
)

router = APIRouter(prefix="/api/auth", tags=["account-recovery"])

RESET_TTL = 15 * 60
VERIFY_TTL = 24 * 60 * 60
REQUEST_COOLDOWN = 60
GENERIC_MESSAGE = (
    "If the account exists, an email will be sent "
    "when email delivery is configured."
)


class EmailRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class TokenRequest(BaseModel):
    token: str = Field(min_length=20, max_length=256)


class ResetRequest(TokenRequest):
    new_password: str = Field(min_length=12, max_length=1024)



def _postgres_runtime():
    import os
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"


def initialize_recovery():
    if _postgres_runtime():
        return
    with connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS account_tokens (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                purpose TEXT NOT NULL
                    CHECK(purpose IN ('reset','verify')),
                created_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)
        db.execute("""
            CREATE INDEX IF NOT EXISTS account_tokens_user_idx
            ON account_tokens(user_id,purpose)
        """)


def cleanup_expired_tokens(now=None):
    now = int(time.time()) if now is None else int(now)
    with connection() as db:
        return db.execute(
            "DELETE FROM account_tokens WHERE expires_at<=?",
            (now,),
        ).rowcount


def send_account_email(address, purpose, token):
    """Send account security messages through server-side EmailJS."""
    config = {
        "service_id": os.getenv("EMAILJS_SERVICE_ID"),
        "template_id": os.getenv("EMAILJS_ACCOUNT_TEMPLATE_ID"),
        "user_id": os.getenv("EMAILJS_PUBLIC_KEY"),
        "accessToken": os.getenv("EMAILJS_PRIVATE_KEY"),
    }

    base = os.getenv("RESUMEPILOT_PUBLIC_URL", "").rstrip("/")

    if not all(config.values()) or base not in (
        "http://localhost:18080",
        "https://resumepilot.cloud",
    ):
        raise RuntimeError("Account email delivery is not configured.")

    if any(c in address for c in ",;<>") or any(c.isspace() for c in address):
        raise RuntimeError("Invalid recipient.")

    if purpose == "reset":
        subject = "ResumePilot AI password reset"
        title = "Reset your password"
        route = "reset-password"
        message = "This password reset link expires in 15 minutes."
    elif purpose == "verify":
        subject = "Verify your ResumePilot AI email"
        title = "Verify your email"
        route = "verify-email"
        message = "This verification link expires in 24 hours."
    else:
        raise ValueError("Invalid email purpose.")

    deliver_email({
        **config,
        "template_params": {
            "to_email": address,
            "subject": subject,
            "title": title,
            "message": message,
            "action_url": f"{base}/{route}?token={token}",
            "action_label": title,
        },
    })


def issue_token(user_id, email, purpose):
    """Issue at most one token per purpose and cooldown period."""
    now = int(time.time())
    ttl = RESET_TTL if purpose == "reset" else VERIFY_TTL
    token = secrets.token_urlsafe(32)
    digest = token_digest(token)

    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        latest = db.execute(
            """SELECT created_at FROM account_tokens
               WHERE user_id=? AND purpose=?
               ORDER BY created_at DESC LIMIT 1""",
            (user_id, purpose),
        ).fetchone()

        if (
            latest is not None
            and now - latest["created_at"] < REQUEST_COOLDOWN
        ):
            return False

        db.execute(
            "DELETE FROM account_tokens WHERE user_id=? AND purpose=?",
            (user_id, purpose),
        )
        db.execute(
            """INSERT INTO account_tokens
               (token_hash,user_id,purpose,created_at,expires_at)
               VALUES(?,?,?,?,?)""",
            (digest, user_id, purpose, now, now + ttl),
        )

    try:
        send_account_email(email, purpose, token)
    except Exception:
        # Invalidate undelivered tokens without exposing them.
        with connection() as db:
            db.execute(
                "DELETE FROM account_tokens WHERE token_hash=?",
                (digest,),
            )
        return False

    return True


@router.post("/forgot-password")
def forgot_password(payload: EmailRequest):
    email = normalized_email(payload.email)

    with connection() as db:
        user = db.execute(
            "SELECT id,email FROM users WHERE email=?",
            (email,),
        ).fetchone()

    if user is not None:
        issue_token(user["id"], user["email"], "reset")

    # Same response for existing and nonexistent accounts.
    return {"message": GENERIC_MESSAGE}


@router.post("/reset-password")
def reset_password(payload: ResetRequest):
    new_hash = hash_password(payload.new_password)
    now = int(time.time())
    digest = token_digest(payload.token)

    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        token = db.execute(
            """SELECT user_id FROM account_tokens
               WHERE token_hash=? AND purpose='reset'
               AND expires_at>?""",
            (digest, now),
        ).fetchone()

        if token is None:
            raise HTTPException(400, "Invalid or expired reset token.")

        user_id = token["user_id"]
        db.execute(
            "UPDATE users SET password_hash=? WHERE id=?",
            (new_hash, user_id),
        )
        db.execute(
            "DELETE FROM sessions WHERE user_id=?",
            (user_id,),
        )
        db.execute(
            "DELETE FROM account_tokens WHERE user_id=?",
            (user_id,),
        )
        db.execute(
            "DELETE FROM auth_login_attempts WHERE email=("
            "SELECT email FROM users WHERE id=?)",
            (user_id,),
        )

    return {
        "success": True,
        "message": "Password reset. Sign in with your new password.",
    }


@router.post("/request-verification")
def request_verification(user=Depends(current_user)):
    with connection() as db:
        row = db.execute(
            "SELECT email_verified FROM users WHERE id=?",
            (user["id"],),
        ).fetchone()

    if row is None:
        raise HTTPException(401, "Invalid account.")

    if row["email_verified"]:
        return {"message": "Email already verified."}

    issued = issue_token(user["id"], user["email"], "verify")

    return {
        "message": (
            "Verification requested."
            if issued
            else "Verification email unavailable or recently requested."
        )
    }


@router.post("/verify-email")
def verify_email(payload: TokenRequest):
    now = int(time.time())
    digest = token_digest(payload.token)

    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        token = db.execute(
            """SELECT user_id FROM account_tokens
               WHERE token_hash=? AND purpose='verify'
               AND expires_at>?""",
            (digest, now),
        ).fetchone()

        if token is None:
            raise HTTPException(
                400, "Invalid or expired verification token."
            )

        db.execute(
            "UPDATE users SET email_verified=1 WHERE id=?",
            (token["user_id"],),
        )
        db.execute(
            """DELETE FROM account_tokens
               WHERE user_id=? AND purpose='verify'""",
            (token["user_id"],),
        )

    return {"success": True, "email_verified": True}


@router.get("/verification-status")
def verification_status(user=Depends(current_user)):
    with connection() as db:
        row = db.execute(
            "SELECT email_verified FROM users WHERE id=?",
            (user["id"],),
        ).fetchone()

    return {"email_verified": bool(row["email_verified"])}

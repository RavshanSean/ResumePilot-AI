"""Local operator reporting; intentionally not exposed over HTTP."""
import argparse
import json
import sqlite3
import time
from pathlib import Path
from app.auth import database_path
from app.operational_metrics import summarize


def report(db, now):
    def scalar(sql, args=()):
        return db.execute(sql, args).fetchone()[0]

    def counts(table, field):
        return dict(db.execute(f"SELECT {field}, COUNT(*) FROM {table} GROUP BY {field}"))

    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    metrics = summarize(db, now)
    return {
        "generated_at_unix": now,
        "operational_metrics": metrics,
        "registered_users": scalar("SELECT COUNT(*) FROM users"),
        "verified_users": scalar("SELECT COUNT(*) FROM users WHERE email_verified=1"),
        "active_sessions": scalar("SELECT COUNT(*) FROM sessions WHERE expires_at>?", (now,)),
        "users_with_active_sessions": scalar("SELECT COUNT(DISTINCT user_id) FROM sessions WHERE expires_at>?", (now,)),
        "available_credits_in_initialized_accounts": scalar("SELECT COALESCE(SUM(balance),0) FROM credit_accounts"),
        "initialized_credit_accounts": scalar("SELECT COUNT(*) FROM credit_accounts"),
        "credit_operations_by_state": counts("credit_operations", "state"),
        "analysis_jobs_by_state": counts("analysis_jobs", "state"),
        "analysis_batches_by_state": counts("analysis_batches", "state"),
        "current_login_failure_counters": scalar("SELECT COALESCE(SUM(failed_count),0) FROM auth_login_attempts"),
        "currently_locked_login_identifiers": scalar("SELECT COUNT(*) FROM auth_login_attempts WHERE locked_until>?", (now,)),
        "support_attempts_last_31_days": scalar("SELECT COUNT(*) FROM support_attempts WHERE created_at>=?", (now-31*86400,)) if "support_attempts" in tables else 0,
        "billing_order_count": scalar("SELECT COUNT(*) FROM billing_orders"),
        "billing_event_count": scalar("SELECT COUNT(*) FROM billing_events"),
        "ai_token_usage": metrics["ai_token_usage"],
        "ai_cost": None,
        "verified_revenue": None,
        "support_delivery_success_count": metrics["support_delivery_success_count"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", help="Exact account email for local operator lookup")
    args = parser.parse_args()
    uri = Path(database_path()).resolve().as_uri() + "?mode=ro"
    with sqlite3.connect(uri, uri=True, timeout=10) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        now = int(time.time())
        if args.email:
            user = db.execute("SELECT id,email,created_at,email_verified FROM users WHERE email=?", (args.email.strip().lower(),)).fetchone()
            if user is None:
                result = {"found": False}
            else:
                result = dict(user)
                result["found"] = True
                uid = user["id"]
                account = db.execute("SELECT balance FROM credit_accounts WHERE user_id=?", (uid,)).fetchone()
                result["initialized_credit_balance"] = account[0] if account else None
                result["active_sessions"] = db.execute("SELECT COUNT(*) FROM sessions WHERE user_id=? AND expires_at>?", (uid,now)).fetchone()[0]
                result["credit_operations_by_state"] = dict(db.execute("SELECT state,COUNT(*) FROM credit_operations WHERE user_id=? GROUP BY state", (uid,)))
        else:
            result = report(db, now)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

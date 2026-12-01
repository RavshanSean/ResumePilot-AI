"""Durable global UTC-day request-attempt cap; failed calls consume allowance."""
import os
from datetime import datetime, timezone
from app.auth import connection


def reserve_provider_attempt():
    raw = os.getenv('RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT', '')
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 6:
        raise RuntimeError('Provider budget not configured.')
    limit = int(raw)
    if not 1 <= limit <= 100000:
        raise RuntimeError('Invalid provider budget.')
    day = datetime.now(timezone.utc).date().isoformat()
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS provider_daily_attempts (day TEXT PRIMARY KEY, attempts INTEGER NOT NULL CHECK(attempts >= 0))')
        db.execute('INSERT OR IGNORE INTO provider_daily_attempts VALUES (?, 0)', (day,))
        changed = db.execute('UPDATE provider_daily_attempts SET attempts=attempts+1 WHERE day=? AND attempts<?', (day, limit))
        if changed.rowcount != 1:
            raise RuntimeError('Daily provider budget exhausted.')

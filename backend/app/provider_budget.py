"""Durable global UTC-day request-attempt cap; failed calls consume allowance."""
import os
from datetime import datetime, timezone
from app.auth import connection
from app.provider_cost import (APPROVED_MODEL, CALL_CEILING_MICROUSD, validate_paid_payload)



def _postgres_runtime():
    import os
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"


def _limits(payload):
    raw = os.getenv('RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT', '')
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 6:
        raise RuntimeError('Provider budget not configured.')
    limit = int(raw)
    if not 1 <= limit <= 100000:
        raise RuntimeError('Invalid provider budget.')
    if os.getenv('RESUMEPILOT_PAID_AI_STOP', '0') == '1':
        raise RuntimeError('Paid AI stopped.')
    # Operator-supplied conservative per-call ceiling, in millionths of USD.
    def positive(name):
        value = os.getenv(name, '')
        if not value.isascii() or not value.isdecimal() or len(value)>12 or int(value)<1:
            raise RuntimeError('Financial budget not configured.')
        return int(value)
    charge = positive('RESUMEPILOT_OPENAI_CALL_CEILING_MICROUSD')
    daily = positive('RESUMEPILOT_OPENAI_DAILY_MICROUSD')
    monthly = positive('RESUMEPILOT_OPENAI_MONTHLY_MICROUSD')
    if (not payload or payload.get('model') != APPROVED_MODEL
            or os.getenv('RESUMEPILOT_BUDGET_MODEL') != APPROVED_MODEL):
        raise RuntimeError('Unapproved budget model.')
    if charge < CALL_CEILING_MICROUSD:
        raise RuntimeError('Financial reservation below approved call ceiling.')
    return limit, charge, daily, monthly


def reserve_provider_attempt(payload=None):
    limit, charge, daily, monthly = _limits(payload)
    validate_paid_payload(payload)
    day = datetime.now(timezone.utc).date().isoformat()
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        if not _postgres_runtime():
            db.execute('CREATE TABLE IF NOT EXISTS provider_daily_attempts (day TEXT PRIMARY KEY, attempts INTEGER NOT NULL CHECK(attempts >= 0))')
        if not _postgres_runtime():
            db.execute('CREATE TABLE IF NOT EXISTS paid_ai_reservations (day TEXT PRIMARY KEY, reserved_microusd INTEGER NOT NULL)')
        spent = db.execute('SELECT coalesce(sum(reserved_microusd),0) FROM paid_ai_reservations WHERE day=?',(day,)).fetchone()[0]
        month = db.execute('SELECT coalesce(sum(reserved_microusd),0) FROM paid_ai_reservations WHERE substr(day,1,7)=?',(day[:7],)).fetchone()[0]
        if spent+charge>daily or month+charge>monthly:
            raise RuntimeError('Financial reservation limit reached.')
        db.execute('INSERT INTO paid_ai_reservations VALUES (?,?) ON CONFLICT(day) DO UPDATE SET reserved_microusd=paid_ai_reservations.reserved_microusd+excluded.reserved_microusd',(day,charge))
        db.execute('INSERT OR IGNORE INTO provider_daily_attempts VALUES (?, 0)', (day,))
        changed = db.execute('UPDATE provider_daily_attempts SET attempts=attempts+1 WHERE day=? AND attempts<?', (day, limit))
        if changed.rowcount != 1:
            raise RuntimeError('Daily provider budget exhausted.')


def budget_available():
    """Read-only advisory capacity check; each real attempt must still reserve."""
    limit, charge, daily, monthly = _limits({'model': os.getenv('RESUMEPILOT_OPENAI_MODEL')})
    if not _postgres_runtime():
        raise RuntimeError('Continuous workers require PostgreSQL.')
    day = datetime.now(timezone.utc).date().isoformat()
    with connection() as db:
        spent = db.execute('SELECT coalesce(sum(reserved_microusd),0) FROM paid_ai_reservations WHERE day=?', (day,)).fetchone()[0]
        month = db.execute('SELECT coalesce(sum(reserved_microusd),0) FROM paid_ai_reservations WHERE substr(day,1,7)=?', (day[:7],)).fetchone()[0]
        row = db.execute('SELECT attempts FROM provider_daily_attempts WHERE day=?', (day,)).fetchone()
        attempts = row[0] if row else 0
    return attempts < limit and spent + charge <= daily and month + charge <= monthly

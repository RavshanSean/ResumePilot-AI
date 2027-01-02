"""Local operational monitoring; no external network calls."""
import os
import sqlite3
import shutil
import time
from pathlib import Path


def security_signals(db, now):
    from datetime import datetime, timezone
    alerts=[]
    if isinstance(db, sqlite3.Connection):
        catalog = "SELECT name FROM sqlite_master WHERE type='table'"
    else:
        catalog = (
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema=current_schema() "
            "AND table_type='BASE TABLE'"
        )
    tables = {r[0] for r in db.execute(catalog)}
    if 'operational_events' in tables:
        for outcome,label in [('unavailable','Recent antivirus availability failure'),('stale_signatures','Recent outdated antivirus signatures'),('blocked','Recent malware protection rejection')]:
            if db.execute("SELECT 1 FROM operational_events WHERE kind='malware_scan' AND outcome=? AND created_at BETWEEN ? AND ? LIMIT 1",(outcome,now-900,now)).fetchone():
                alerts.append(label)
    if 'request_diagnostics' in tables:
        count=db.execute("SELECT count(*) FROM request_diagnostics WHERE route='/api/auth/login' AND status IN (401,403,429) AND created_at BETWEEN ? AND ?",(now-300,now)).fetchone()[0]
        if count>=10: alerts.append('Login denial threshold exceeded')
    for table in ('auth_login_attempts','auth_source_attempts'):
        if table in tables and db.execute('SELECT 1 FROM '+table+' WHERE locked_until>? LIMIT 1',(now,)).fetchone():
            alerts.append('Active authentication lockout: '+table)
    day=datetime.fromtimestamp(now,timezone.utc).date().isoformat()
    def limit(name):
        raw=os.getenv(name,'')
        return int(raw) if raw.isascii() and raw.isdecimal() and len(raw)<=12 and int(raw)>0 else None
    charge=limit('RESUMEPILOT_OPENAI_CALL_CEILING_MICROUSD')
    if 'paid_ai_reservations' in tables and charge:
        for label,sql,arg,key in [('Daily','day=?',day,'RESUMEPILOT_OPENAI_DAILY_MICROUSD'),('Monthly','substr(day,1,7)=?',day[:7],'RESUMEPILOT_OPENAI_MONTHLY_MICROUSD')]:
            cap=limit(key)
            spent=db.execute('SELECT coalesce(sum(reserved_microusd),0) FROM paid_ai_reservations WHERE '+sql,(arg,)).fetchone()[0]
            if cap and spent+charge>cap: alerts.append(label+' paid AI reservation ceiling reached')
    cap=limit('RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT')
    if cap and 'provider_daily_attempts' in tables:
        row=db.execute('SELECT attempts FROM provider_daily_attempts WHERE day=?',(day,)).fetchone()
        if row and row[0]>=cap: alerts.append('Daily AI request ceiling reached')
    return alerts


def check(path, now):
    if os.getenv('RESUMEPILOT_DATABASE_ENGINE') == 'postgres-rehearsal':
        return check_postgres(now)
    alerts = []
    try:
        with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=3) as db:
            db.execute('SELECT COUNT(*) FROM sqlite_master').fetchone()
    except (OSError, sqlite3.Error):
        alerts.append('Database unavailable')
    try:
        usage = shutil.disk_usage(path.parent)
        if usage.free / usage.total < .15:
            alerts.append('Disk free space below 15%')
        backups = list((path.parent / 'private_backups').glob('backup-*.sqlite'))
        newest = max((p.stat().st_mtime for p in backups), default=0)
        if now - newest >= 7 * 3600:
            alerts.append('No recent local backup within seven hours')
    except OSError:
        alerts.append('Storage monitoring unavailable')
    try:
        with sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True, timeout=3) as db:
            db.execute('PRAGMA query_only=ON')
            alerts.extend(security_signals(db, now))
    except sqlite3.Error:
        alerts.append('Security signal monitoring unavailable')
    return alerts



def _postgres_backup_receipt_signals(now):
    """Fallback when the private host backup directory is not container-readable."""
    try:
        from app.postgres_adapter import connection
        with connection(write=False) as db:
            row = db.execute(
                "SELECT created_at,outcome FROM operational_events "
                "WHERE kind='postgres_backup' "
                "AND outcome IN ('verified','verified_low_disk') "
                "ORDER BY created_at DESC,id DESC LIMIT 1"
            ).fetchone()
        if row is None:
            return ['No recent PostgreSQL backup within seven hours']
        stamp, outcome = row[0], row[1]
        alerts = []
        if stamp > now + 300:
            alerts.append('PostgreSQL backup timestamp invalid')
        elif now - stamp >= 7 * 3600:
            alerts.append('No recent PostgreSQL backup within seven hours')
        if outcome == 'verified_low_disk':
            alerts.append('Backup disk free space below 15%')
        return alerts
    except Exception:
        return ['PostgreSQL backup monitoring unavailable']


def daily_backup_status(path, now):
    import json
    try:
        if path.stat().st_size > 4096:
            raise ValueError("Oversized receipt")
        receipt = json.loads(path.read_text())
        stamp = receipt["created_at"]
        size = receipt["bytes"]
        free = receipt["free_percent"]
        if any(type(v) is not int for v in (stamp, size, free)):
            raise ValueError("Invalid receipt")
        if stamp <= 0 or stamp > now + 300 or size <= 0 or not 0 <= free <= 100:
            raise ValueError("Invalid receipt")
    except (OSError, ValueError, KeyError, TypeError):
        return {
            "status": "Unavailable",
            "signals": ["Daily backup receipt missing or invalid"],
        }

    age = max(0, now - stamp)
    signals = []
    if age >= 26 * 3600:
        signals.append("Daily encrypted backup is stale")
    if free < 15:
        signals.append("Backup disk free space below 15%")

    return {
        "status": "WARNING" if signals else "OK",
        "archive_bytes": size,
        "age_hours": round(age / 3600, 2),
        "disk_free_percent": free,
        "signals": signals,
    }


def postgres_backup_signals(now):
    receipt = os.getenv("RESUMEPILOT_DAILY_BACKUP_RECEIPT")
    if receipt:
        return daily_backup_status(Path(receipt), now)["signals"]
    alerts = []
    root = Path(os.getenv(
        'RESUMEPILOT_POSTGRES_BACKUP_DIR',
        '/postgres-backups'
    ))

    def unavailable():
        if os.getenv('RESUMEPILOT_DATABASE_ENGINE') == 'postgres-rehearsal':
            return _postgres_backup_receipt_signals(now)
        return ['PostgreSQL backup monitoring unavailable']

    try:
        if not root.is_dir():
            return unavailable()

        backups = [
            p for p in root.iterdir()
            if p.name.startswith('cutover-') and p.name.endswith('.dump')
            if p.is_file() and not p.is_symlink()
            and p.stat().st_size > 0
        ]

        if not backups and os.getenv('RESUMEPILOT_DATABASE_ENGINE') == 'postgres-rehearsal':
            return _postgres_backup_receipt_signals(now)

        newest = max(
            (p.stat().st_mtime for p in backups),
            default=0
        )

        if newest > now + 300:
            alerts.append('PostgreSQL backup timestamp invalid')
        elif now - newest >= 7 * 3600:
            alerts.append('No recent PostgreSQL backup within seven hours')

        usage = shutil.disk_usage(root)
        if usage.free / usage.total < .15:
            alerts.append('Backup disk free space below 15%')

    except OSError:
        return unavailable()

    return alerts


def storage_lifecycle_signals(now):
    from app.postgres_adapter import connection

    alerts = []

    try:
        with connection(write=False) as db:
            stale = db.execute(
                "SELECT COUNT(*) FROM storage_write_intents "
                "WHERE created_at <= ?",
                (int(now) - 86400,)
            ).fetchone()[0]

            if stale:
                alerts.append('Stale storage write intents detected')

            for table in (
                'storage_deletion_queue',
                'saved_storage_deletions'
            ):
                count = db.execute(
                    "SELECT COUNT(*) FROM " + table +
                    " WHERE attempts >= 5 OR created_at <= ?",
                    (int(now) - 86400,)
                ).fetchone()[0]

                if count:
                    alerts.append(
                        'Storage deletion backlog: ' + table
                    )

    except Exception:
        alerts.append('Storage lifecycle monitoring unavailable')

    return alerts


def check_postgres(now):
    from app.postgres_adapter import connection
    alerts = []
    try:
        with connection(write=False) as db:
            db.execute('SELECT 1').fetchone()
            alerts.extend(security_signals(db, now))
    except Exception:
        alerts.append('PostgreSQL database or security monitoring unavailable')
    alerts.extend(postgres_backup_signals(now))
    alerts.extend(storage_lifecycle_signals(now))
    return alerts


def main():
    path = Path(os.environ['RESUMEPILOT_DATABASE'])
    previous = None
    last = 0
    while True:
        now = time.time()
        alerts = check(path, now)
        if alerts != previous or now - last >= 3600:
            print(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now)), '; '.join(alerts) or 'Checks passed', flush=True)
            previous, last = alerts, now
        time.sleep(60)


if __name__ == '__main__':
    main()

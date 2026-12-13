"""Local operational monitoring; no external network calls."""
import os
import sqlite3
import shutil
import time
from pathlib import Path


def check(path, now):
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

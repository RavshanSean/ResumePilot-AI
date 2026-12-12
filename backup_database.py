import sqlite3, sys, os
from pathlib import Path
src=Path(os.environ.get('RESUMEPILOT_DATABASE','/data/staging.sqlite'))
if len(sys.argv)!=2: raise SystemExit('Usage: backup_database.py OUTPUT')
dst=Path(sys.argv[1]); fd=os.open(dst,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600); os.close(fd)
try:
    with sqlite3.connect(src.resolve().as_uri()+'?mode=ro',uri=True) as source, sqlite3.connect(dst) as target:
        source.backup(target)
        if target.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise RuntimeError('Backup integrity failure')
except BaseException:
    dst.unlink(missing_ok=True); raise
print('Verified SQLite backup:',dst)

import os, sqlite3, time, logging, fcntl
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing

INTERVAL=21600
RETENTION=30*86400

def backup_once(source, folder):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder.chmod(0o700)
    with (folder/'.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        dest=folder/f'backup-{stamp}.sqlite'
        temp=folder/f'.{stamp}.partial'
        fd=os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True,timeout=30)) as src, closing(sqlite3.connect(temp)) as dst:
                src.backup(dst)
                if dst.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
                    raise RuntimeError('Backup integrity failure')
            with temp.open('rb') as f: os.fsync(f.fileno())
            os.replace(temp,dest)
            fd=os.open(folder,os.O_RDONLY)
            try: os.fsync(fd)
            finally: os.close(fd)
            for old in folder.glob('backup-*.sqlite'):
                if old!=dest and old.stat().st_mtime<time.time()-RETENTION:
                    old.unlink()
            return dest
        finally:
            temp.unlink(missing_ok=True)

def main():
    logging.basicConfig(level=logging.INFO)
    source=Path(os.environ.get('RESUMEPILOT_DATABASE','/data/staging.sqlite'))
    folder=source.parent/'private_backups'
    while True:
        try:
            logging.info('Verified backup: %s',backup_once(source,folder).name)
            time.sleep(INTERVAL)
        except Exception:
            logging.exception('Backup failed; retry in five minutes')
            time.sleep(300)

if __name__=='__main__': main()

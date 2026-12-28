#!/usr/bin/env python3
"""Local PostgreSQL rehearsal backups; run on the Docker host."""
import argparse
import datetime as dt
import fcntl
import os
from pathlib import Path
import subprocess
import shutil
import tempfile
import uuid

ROOT = Path.home() / 'ResumePilot-Private' / 'postgres-backups'
CONTAINER = 'resumepilot-postgres'

def pg(command, *args, **kwargs):
    return subprocess.run(['docker','exec','-i',CONTAINER,'sh','-ec', 'export PGPASSWORD="$POSTGRES_PASSWORD"; exec "$@"', 'sh', command, *args], check=True, **kwargs)

def backup():
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    final = ROOT / f'cutover-{stamp}.dump'
    fd, name = tempfile.mkstemp(dir=ROOT, suffix='.partial')
    try:
        with os.fdopen(fd,'wb') as out:
            pg('pg_dump','-U','resumepilot','-d','resumepilot_cutover','-Fc','--schema=migration_rehearsal','--no-owner','--no-acl',stdout=out)
            out.flush(); os.fsync(out.fileno())
        with open(name,'rb') as src:
            pg('pg_restore','--list',stdin=src,stdout=subprocess.DEVNULL)
        os.replace(name,final)
        print('PASS: Backup created:',final,flush=True)
        return final
    finally:
        Path(name).unlink(missing_ok=True)

def restore(path):
    db = 'rp_restore_' + uuid.uuid4().hex
    pg('createdb','-U','resumepilot',db)
    try:
        with path.open('rb') as src:
            pg('pg_restore','-U','resumepilot','-d',db,'--exit-on-error','--no-owner','--no-acl',stdin=src)
        pg('psql','-X','-U','resumepilot','-d',db,'-v','ON_ERROR_STOP=1','-c',"DO $$ BEGIN IF (SELECT count(*) FROM information_schema.tables WHERE table_schema='migration_rehearsal' AND table_type='BASE TABLE') < 25 OR to_regclass('migration_rehearsal.users') IS NULL OR to_regclass('migration_rehearsal.billing_orders') IS NULL THEN RAISE EXCEPTION 'Missing required tables'; END IF; END $$;")
        print('PASS: Temporary database restoration',flush=True)
    finally:
        pg('dropdb','-U','resumepilot','--if-exists',db)

def record_verified_backup():
    """Publish only aggregate host backup health; never expose dump paths or contents."""
    usage = shutil.disk_usage(ROOT)
    outcome = 'verified_low_disk' if usage.free / usage.total < .15 else 'verified'
    pg('psql','-X','-U','resumepilot','-d','resumepilot_cutover',
       '-v','ON_ERROR_STOP=1','-c',
       "INSERT INTO migration_rehearsal.operational_events"
       "(created_at,kind,outcome) VALUES "
       "(EXTRACT(EPOCH FROM clock_timestamp())::bigint,'postgres_backup','"
       + outcome + "')", stdout=subprocess.DEVNULL)
    print('PASS: Aggregate backup health recorded',flush=True)


def main():
    p=argparse.ArgumentParser(); p.add_argument('--verify-restore',action='store_true'); a=p.parse_args()
    os.umask(0o077); ROOT.mkdir(parents=True,exist_ok=True,mode=0o700); ROOT.chmod(0o700)
    with (ROOT/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        path=backup()
        if a.verify_restore: restore(path)
        cutoff=dt.datetime.now().timestamp()-30*86400
        for old in ROOT.glob('cutover-*.dump'):
            if old != path and old.is_file() and not old.is_symlink() and old.stat().st_mtime < cutoff: old.unlink()
        record_verified_backup()
    print('ALL REQUESTED BACKUP CHECKS PASSED',flush=True)

if __name__=='__main__': main()

"""Explicit offline synchronization maintenance, without AI or billing."""
import argparse
import json
import os
from app.sync_recovery import recover_page



def _postgres_runtime():
    import os
    return os.getenv("RESUMEPILOT_DATABASE_ENGINE") == "postgres-rehearsal"


def run_sweep(*, max_pages=5, limit=20, after=None):
    if os.getenv('RESUMEPILOT_ENABLE_RECOVERY_SWEEP') != '1':
        raise RuntimeError('Recovery sweep disabled.')
    if type(max_pages) is not int or not 1 <= max_pages <= 100:
        raise ValueError('Invalid page count.')
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError('Invalid page size.')
    totals = {'pages': 0, 'succeeded': 0, 'failed': 0, 'more': False}
    for _ in range(max_pages):
        page = recover_page(limit=limit, after=after)
        totals['pages'] += 1
        for key in ('succeeded', 'failed'):
            totals[key] += page[key]
        after = page['next_cursor']
        if after is None:
            break
    totals['more'] = after is not None
    return totals, after


def run_checkpointed(*, max_pages=5, limit=20):
    """Offline single-operator sweep; checkpoint after each successful page."""
    from app.auth import connection
    if os.getenv('RESUMEPILOT_ENABLE_RECOVERY_SWEEP') != '1':
        raise RuntimeError('Recovery sweep disabled.')
    if type(max_pages) is not int or not 1 <= max_pages <= 100:
        raise ValueError('Invalid page count.')
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError('Invalid page size.')
    with connection() as db:
        if not _postgres_runtime():
            db.execute('CREATE TABLE IF NOT EXISTS recovery_checkpoint (id INTEGER PRIMARY KEY CHECK(id=1), cursor_json TEXT NOT NULL)')
        row = db.execute('SELECT cursor_json FROM recovery_checkpoint WHERE id=1').fetchone()
    after = json.loads(row[0]) if row else None
    totals = {'pages': 0, 'succeeded': 0, 'failed': 0, 'more': False}
    for _ in range(max_pages):
        page = recover_page(limit=limit, after=after)
        totals['pages'] += 1
        for key in ('succeeded', 'failed'):
            totals[key] += page[key]
        if page['failed']:
            totals['more'] = True
            return totals, after
        after = page['next_cursor']
        with connection() as db:
            if after is None:
                db.execute('DELETE FROM recovery_checkpoint WHERE id=1')
            else:
                db.execute('INSERT INTO recovery_checkpoint VALUES (1,?) ON CONFLICT(id) DO UPDATE SET cursor_json=excluded.cursor_json', (json.dumps(after),))
        if after is None:
            break
    totals['more'] = after is not None
    return totals, after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-offline', action='store_true')
    parser.add_argument('--max-pages', type=int, default=5)
    parser.add_argument('--limit', type=int, default=20)
    parser.add_argument('--resume-checkpoint', action='store_true')
    args = parser.parse_args()
    if not args.confirm_offline:
        parser.error('Stop uploaders and workers before confirming offline maintenance.')
    try:
        runner = run_checkpointed if args.resume_checkpoint else run_sweep
        totals, _ = runner(max_pages=args.max_pages, limit=args.limit)
    except Exception:
        print('Recovery sweep unavailable. Check configuration and database.')
        return 1
    print(json.dumps(totals))
    return 1 if totals['failed'] else (2 if totals['more'] else 0)


if __name__ == '__main__':
    raise SystemExit(main())

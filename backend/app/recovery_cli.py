"""Explicit offline synchronization maintenance, without AI or billing."""
import argparse
import json
import os
from app.sync_recovery import recover_page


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-offline', action='store_true')
    parser.add_argument('--max-pages', type=int, default=5)
    parser.add_argument('--limit', type=int, default=20)
    args = parser.parse_args()
    if not args.confirm_offline:
        parser.error('Stop uploaders and workers before confirming offline maintenance.')
    try:
        totals, _ = run_sweep(max_pages=args.max_pages, limit=args.limit)
    except Exception:
        print('Recovery sweep unavailable. Check configuration and database.')
        return 1
    print(json.dumps(totals))
    return 1 if totals['failed'] else (2 if totals['more'] else 0)


if __name__ == '__main__':
    raise SystemExit(main())

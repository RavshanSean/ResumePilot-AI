"""Explicit database routing for runtime services."""
import os
import sqlite3
from contextlib import contextmanager, closing


def postgres_runtime():
    engine = os.getenv('RESUMEPILOT_DATABASE_ENGINE', 'sqlite')
    if engine not in ('sqlite', 'postgres-rehearsal'):
        raise RuntimeError('Unsupported database engine')
    return engine == 'postgres-rehearsal'


@contextmanager
def service_connection(path, timeout=3, write=True):
    if postgres_runtime():
        from app.postgres_adapter import connection
        with connection(write=write) as db:
            yield db
    else:
        target = path
        if not write:
            from pathlib import Path
            target = Path(path).resolve().as_uri() + '?mode=ro'
        with closing(sqlite3.connect(target, timeout=timeout, uri=not write)) as db:
            with db:
                if not write:
                    db.row_factory = sqlite3.Row
                    db.execute('PRAGMA query_only=ON')
                yield db

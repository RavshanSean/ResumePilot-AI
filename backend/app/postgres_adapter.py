"""Experimental PostgreSQL adapter; never enabled implicitly."""
from contextlib import contextmanager
import re
import os
import sqlite3
import psycopg
from psycopg import sql
from app.postgres_connection import configuration
from app.postgres_compat import CompatibleRow, translate_statement

class Cursor:
    def __init__(self, cursor):
        self.cursor = cursor
    @property
    def rowcount(self):
        return self.cursor.rowcount
    def convert(self, row):
        if row is None:
            return None
        return CompatibleRow([c.name for c in self.cursor.description], row)
    def fetchone(self):
        return self.convert(self.cursor.fetchone())
    def fetchall(self):
        return [self.convert(row) for row in self.cursor.fetchall()]
    def __iter__(self):
        for row in self.cursor:
            yield self.convert(row)

class Connection:
    def __init__(self, db):
        self.db = db
    def execute(self, statement, params=()):
        statement = statement.strip()
        match = re.fullmatch(r"PRAGMA table_info\(([a-zA-Z_][a-zA-Z_0-9]*)\)", statement, re.I)
        if match:
            statement = "SELECT column_name AS name FROM information_schema.columns WHERE table_schema=current_schema() AND table_name=? ORDER BY ordinal_position"
            params = (match.group(1),)
        elif "sqlite_master" in statement.lower():
            match = re.fullmatch(
                r"SELECT 1 FROM sqlite_master WHERE "
                r"(?:type='table' AND )?name='([a-zA-Z_][a-zA-Z_0-9]*)'",
                statement, re.I
            )
            if match:
                statement = (
                    "SELECT 1 FROM information_schema.tables "
                    "WHERE table_schema=current_schema() "
                    "AND table_type='BASE TABLE' AND table_name=?"
                )
                params = (match.group(1),)
            elif re.fullmatch(
                r"SELECT name FROM sqlite_master WHERE type='table'",
                statement, re.I
            ):
                statement = (
                    "SELECT table_name AS name "
                    "FROM information_schema.tables "
                    "WHERE table_schema=current_schema() "
                    "AND table_type='BASE TABLE'"
                )
            else:
                raise NotImplementedError(
                    "Explicit catalog migration required"
                )
        try:
            return Cursor(self.db.execute(translate_statement(statement), params))
        except psycopg.IntegrityError as exc:
            raise sqlite3.IntegrityError('Database constraint violation') from exc
    def executemany(self, statement, params):
        cursor = self.db.cursor()
        try:
            cursor.executemany(translate_statement(statement), params)
        except psycopg.IntegrityError as exc:
            raise sqlite3.IntegrityError('Database constraint violation') from exc
        return Cursor(cursor)
    def commit(self):
        raise NotImplementedError('Explicit commit requires migration review')
    def rollback(self):
        self.db.rollback()

@contextmanager
def connection(write=True):
    if os.getenv("RESUMEPILOT_POSTGRES_ENABLED") != "1":
        raise RuntimeError("PostgreSQL integration disabled.")
    # All cooperating transactions take the same lock, including implicit writes.
    # This is deliberately conservative and is not a scalable final design.
    with psycopg.connect(**configuration()) as db:
        if not write:
            db.execute("SET TRANSACTION READ ONLY")
        db.execute("SET LOCAL statement_timeout = '30s'")
        db.execute("SET LOCAL lock_timeout = '10s'")
        db.execute(sql.SQL('SET LOCAL search_path TO {}, pg_catalog').format(sql.Identifier('migration_rehearsal')))
        if write:
            db.execute('SELECT pg_advisory_xact_lock(73482019)')
        yield Connection(db)

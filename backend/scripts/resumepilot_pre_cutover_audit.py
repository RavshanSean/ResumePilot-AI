#!/usr/bin/env python3
"""ResumePilot PostgreSQL pre-cutover inventory. Strictly read-only.

Run inside the backend Docker image with the restricted PostgreSQL role.
Mount an immutable SQLite backup as /audit/source.sqlite. The tool does not
print account data, email addresses, resume bytes, or credentials.
"""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

SOURCE_TABLE_EXCLUSIONS = {"sqlite_sequence", "sqlite_stat1", "sqlite_stat4"}
SENSITIVE_TABLES = {"users", "sessions", "credit_accounts", "credit_operations", "billing_orders", "billing_events", "saved_resumes", "saved_job_originals", "analysis_batches", "analysis_jobs", "analysis_job_inputs", "analysis_job_requirements", "temporary_resume_files", "support_tickets", "support_ticket_events", "account_tokens", "admin_audit", "admin_suspensions"}

def quote(identifier):
    if not identifier or not identifier.replace('_', '').isalnum() or identifier[0].isdigit():
        raise ValueError('Unexpected identifier')
    return '"' + identifier + '"'

def sqlite_inventory(uri):
    con = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        con.execute('PRAGMA query_only = ON')
        con.execute('PRAGMA busy_timeout = 5000')
        verdict = con.execute('PRAGMA quick_check').fetchone()[0]
        if verdict != 'ok':
            raise RuntimeError('SQLite quick_check failed')
        tables = sorted(row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
        details = {}
        for table in tables:
            columns = {r[1]: r[2] for r in con.execute('PRAGMA table_info(' + quote(table) + ')')}
            num = con.execute('SELECT COUNT(*) FROM ' + quote(table)).fetchone()[0]
            details[table] = {'rows': num, 'columns': columns}
        return details
    finally:
        con.close()

def postgres_inventory():
    import psycopg
    from app.postgres_connection import configuration
    from psycopg import sql
    kwargs = configuration()
    if kwargs['user'] != 'resumepilot_app':
        raise RuntimeError('Restricted application role required')
    with psycopg.connect(**kwargs) as con:
        con.execute('SET TRANSACTION READ ONLY')
        con.execute("SET LOCAL statement_timeout = '30s'")
        con.execute("SET LOCAL lock_timeout = '5s'")
        con.execute(sql.SQL('SET LOCAL search_path TO {}, pg_catalog').format(sql.Identifier('migration_rehearsal')))
        schema = con.execute('SELECT current_schema()').fetchone()[0]
        if schema != 'migration_rehearsal':
            raise RuntimeError('Wrong PostgreSQL schema')
        role = con.execute('SELECT current_user').fetchone()[0]
        if role != 'resumepilot_app':
            raise RuntimeError('Wrong PostgreSQL role')
        tables = [r[0] for r in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='migration_rehearsal' AND table_type='BASE TABLE' ORDER BY table_name")]
        details = {}
        for table in tables:
            columns = {r[0]:r[1] for r in con.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_schema='migration_rehearsal' AND table_name=%s", (table,))}
            rows = con.execute(sql.SQL('SELECT COUNT(*) FROM {}').format(sql.Identifier(table))).fetchone()[0]
            details[table] = {'rows': rows, 'columns': columns}
        return details

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sqlite', default='/audit/source.sqlite')
    args = parser.parse_args()
    if os.getenv('RESUMEPILOT_POSTGRES_ENABLED') != '1':
        parser.error('PostgreSQL integration flag must be enabled')
    if os.getenv('RESUMEPILOT_DATABASE_ENGINE') != 'postgres-rehearsal':
        parser.error('Expected PostgreSQL rehearsal engine')
    source = Path(args.sqlite)
    if not source.is_file() or source.is_symlink():
        parser.error('Mounted SQLite snapshot missing or unsafe')
    src_uri = source.resolve().as_uri() + '?mode=ro&immutable=1'
    sqlite = sqlite_inventory(src_uri)
    postgres = postgres_inventory()
    missing = sorted(set(sqlite) - set(postgres))
    extra = sorted(set(postgres) - set(sqlite))
    missing_columns = {table:sorted(set(sqlite[table]['columns']) - set(postgres[table]['columns'])) for table in set(sqlite) & set(postgres)}
    missing_columns = {k:v for k,v in sorted(missing_columns.items()) if v}
    nonempty_destination = {table: postgres[table]['rows'] for table in sorted(SENSITIVE_TABLES & set(postgres)) if postgres[table]['rows']}
    source_counts = {table: sqlite[table]['rows'] for table in sorted(sqlite)}
    result = {
        'kind':'READ_ONLY_PRE_CUTOVER_AUDIT',
        'schema':'migration_rehearsal',
        'sqlite_quick_check':'ok',
        'source_table_count':len(sqlite),
        'destination_table_count':len(postgres),
        'missing_destination_tables':missing,
        'missing_destination_columns':missing_columns,
        'destination_only_tables':extra,
        'source_row_counts':source_counts,
        'nonempty_sensitive_destination_tables':nonempty_destination,
        'contains_no_data_changes':True,
        'cutover_authorized':False,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    blockers = bool(missing or missing_columns)
    if nonempty_destination:
        print('BLOCKER: Rehearsal contains existing sensitive rows. A migration plan must reconcile them; never blindly import.',file=sys.stderr)
        blockers = True
    if blockers:
        print('STATUS: REVIEW REQUIRED. DO NOT SWITCH DATABASES.',file=sys.stderr)
        return 2
    print('STATUS: SCHEMA INVENTORY PASSED. DATA MIGRATION NOT YET PERFORMED.')
    return 0

if __name__ == '__main__':
    sys.exit(main())

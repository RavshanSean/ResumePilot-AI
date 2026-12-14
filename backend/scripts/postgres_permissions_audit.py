"""Read-only rehearsal permissions and transaction-lock audit; run inside backend image."""
import os
from app.postgres_adapter import connection

EXPECTED = set('account_tokens admin_audit admin_suspensions analysis_batches analysis_jobs analysis_job_inputs analysis_job_requirements api_rate_windows audience_counts audience_daily auth_login_attempts auth_source_attempts billing_orders billing_events candidate_folder_entries credit_accounts credit_operations operational_events request_diagnostics sessions support_attempts support_tickets support_ticket_events temporary_resume_files users bulk_upload_sessions bulk_chunk_manifests bulk_stored_files saved_resumes saved_job_originals deleted_job_originals paid_ai_reservations provider_daily_attempts recovery_checkpoint'.split())

def main():
    assert os.environ.get('RESUMEPILOT_DATABASE_ENGINE') == 'postgres-rehearsal'
    with connection(write=False) as db:
        assert tuple(db.execute('SELECT current_user,current_schema()').fetchone()) == ('resumepilot_app','migration_rehearsal')
        assert db.execute('SHOW transaction_read_only').fetchone()[0] == 'on'
        assert not any(db.execute('SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=current_user').fetchone())
        assert not db.execute("SELECT has_schema_privilege(current_user,current_schema(),'CREATE')").fetchone()[0]
        assert not db.execute("SELECT has_database_privilege(current_user,current_database(),'CREATE')").fetchone()[0]
        tables = {r[0] for r in db.execute("SELECT table_name FROM information_schema.tables WHERE table_schema=current_schema() AND table_type='BASE TABLE'")}
        assert EXPECTED <= tables, EXPECTED-tables
        for table in sorted(EXPECTED):
            for privilege in ('SELECT','INSERT','UPDATE','DELETE'):
                assert db.execute('SELECT has_table_privilege(current_user,?,?)',('migration_rehearsal.'+table,privilege)).fetchone()[0], (table,privilege)
            for privilege in ('TRUNCATE','TRIGGER'):
                assert not db.execute('SELECT has_table_privilege(current_user,?,?)',('migration_rehearsal.'+table,privilege)).fetchone()[0], (table,privilege)
        triggers={r[0] for r in db.execute("SELECT tgname FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=current_schema() AND NOT t.tgisinternal AND t.tgenabled IN ('O','A')")}
        assert {'admin_block_session','remember_original_deletion'} <= triggers, triggers
        print('PASS: restricted role, 34 required tables, read-only mode and enabled triggers')
    with connection(write=True) as db:
        assert db.execute("SELECT EXISTS (SELECT 1 FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND classid=0 AND objid=73482019 AND objsubid=1 AND granted)").fetchone()[0]
        print('PASS: write transaction advisory lock')
    print('ALL PERMISSIONS AUDIT CHECKS PASSED')

if __name__=='__main__': main()

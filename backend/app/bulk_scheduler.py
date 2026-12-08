"""Opt-in bounded scheduling; existing IDs are never charged again."""
import os
from app.auth import connection
from app.bulk_analysis import iter_analysis_chunks
from app.async_submission import validate_submission
from app.batch_journal import claim_and_reserve, fingerprint_batch
from app.job_queue import stage_job_inputs
from app.async_routes import rollback_failed_submission


def schedule_bulk(user_id, session_id, requirements):
    if os.getenv('RESUMEPILOT_ENABLE_BULK_SCHEDULER') != '1':
        raise RuntimeError('Bulk scheduling disabled.')
    scheduled = []
    for rid, uploads in iter_analysis_chunks(user_id, session_id, requirements):
        validate_submission(rid, requirements, uploads)
        with connection() as db:
            existing = db.execute('SELECT 1 FROM analysis_batches WHERE user_id=? AND request_id=?', (user_id, rid)).fetchone()
        if existing:
            continue
        replay = claim_and_reserve(user_id, rid, fingerprint_batch(requirements, uploads), len(uploads))
        if replay is not None:
            continue
        try:
            stage_job_inputs(user_id, rid, requirements, uploads, ttl_seconds=86400)
        except BaseException:
            rollback_failed_submission(user_id, rid)
            raise
        scheduled.append(rid)
    return scheduled

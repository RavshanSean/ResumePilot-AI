"""Idempotent indexing of completed worker results for manual review."""
import json
from app.auth import connection
from app.candidate_folders import initialize_folders


def sync_completed_job(user_id, request_id):
    initialize_folders()
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute("SELECT response_json FROM analysis_batches WHERE user_id=? AND request_id=? AND state='completed'", (user_id, request_id)).fetchone()
        if row is None or row[0] is None:
            raise LookupError('Analysis unavailable.')
        payload = json.loads(row[0])
        if not isinstance(payload, list):
            raise ValueError('Expected worker results.')
        added = 0
        for position, item in enumerate(payload):
            if not isinstance(item, dict) or 'error' in item:
                continue
            result = item.get('result', item)
            if not isinstance(result, dict) or not isinstance(result.get('evidence'), list):
                continue
            added += db.execute("INSERT INTO candidate_folder_entries(user_id,request_id,position,category) VALUES (?,?,?,'Needs Review') ON CONFLICT(user_id,request_id,position) DO NOTHING", (user_id, request_id, position)).rowcount
        return added

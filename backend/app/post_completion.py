"""Opt-in post-settlement synchronization; never rerun paid analysis."""
import os
from app.folder_sync import sync_completed_job
from app.original_sync import sync_originals


def synchronize_completed(claim):
    if os.getenv('RESUMEPILOT_ENABLE_POST_COMPLETION') != '1':
        return
    uid, rid = claim['user_id'], claim['request_id']
    sync_completed_job(uid, rid)
    if os.getenv('RESUMEPILOT_ENABLE_SAVED_RESUMES') == '1':
        sync_originals(uid, rid)

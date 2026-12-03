"""Explicit recovery of a completed job; no provider or credit calls."""
import os
from app.post_completion import synchronize_completed


def recover_completed(user_id, request_id):
    if os.getenv('RESUMEPILOT_ENABLE_POST_COMPLETION') != '1':
        raise RuntimeError('Synchronization disabled.')
    synchronize_completed({'user_id': user_id, 'request_id': request_id})

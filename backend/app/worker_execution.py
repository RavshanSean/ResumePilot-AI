"""Single-job processing foundation; results are not yet committed."""
from contextvars import ContextVar
from app.job_queue import claim_staged_job, heartbeat
from app.worker_inputs import load_worker_inputs


_current_lease = ContextVar('current_worker_lease', default=None)


def check_worker_lease():
    current = _current_lease.get()
    if current is None:
        return
    claim, seconds = current
    if not heartbeat(claim['user_id'], claim['request_id'], claim['lease_token'], seconds):
        raise RuntimeError('Worker lease lost during processing.')


def execute_one(processor, lease_seconds=60):
    """Return a fenced provisional result; never finalize credits or jobs.

    Processor must be bounded and side-effect-free. Failures leave the lease
    for controlled recovery. Do not use with paid providers yet.
    """
    if not callable(processor):
        raise TypeError('Processor must be callable.')
    claim = claim_staged_job(lease_seconds=lease_seconds)
    if claim is None:
        return None
    requirements, uploads = load_worker_inputs(claim, lease_seconds)
    token = _current_lease.set((claim, lease_seconds))
    try:
        result = processor(requirements, uploads)
    finally:
        _current_lease.reset(token)
    if not heartbeat(claim['user_id'], claim['request_id'], claim['lease_token'], lease_seconds):
        raise RuntimeError('Worker lease lost during processing.')
    return claim, result

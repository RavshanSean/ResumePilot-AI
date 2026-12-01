"""Explicit standalone worker, bounded per invocation; never auto-started by HTTP."""
import os
import time
from app.worker_extraction import process_one_resume_job


def run_worker(*, max_jobs=1, idle_seconds=2, max_idle=5, process=None, sleep=time.sleep):
    for flag in ('RESUMEPILOT_ENABLE_WORKER_LOOP', 'RESUMEPILOT_ENABLE_AI_WORKER', 'RESUMEPILOT_ENABLE_OPENAI'):
        if os.getenv(flag) != '1':
            raise RuntimeError('Worker disabled.')
    if not os.getenv('OPENAI_API_KEY') or not os.getenv('RESUMEPILOT_OPENAI_MODEL'):
        raise RuntimeError('Provider configuration missing.')
    if type(max_jobs) is not int or not 1 <= max_jobs <= 100:
        raise ValueError('Invalid job limit.')
    if type(max_idle) is not int or not 1 <= max_idle <= 100 or not 1 <= idle_seconds <= 60:
        raise ValueError('Invalid idle limits.')
    process = process or process_one_resume_job
    completed = idle = 0
    while completed < max_jobs and idle < max_idle:
        # Fail closed on processing errors; never automatically retry paid calls.
        result = process()
        if result is True:
            completed += 1
            idle = 0
        elif result is False:
            idle += 1
            if idle < max_idle:
                sleep(idle_seconds)
        else:
            raise RuntimeError('Invalid worker result.')
    return completed

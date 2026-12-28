"""Standalone PostgreSQL worker. Explicit paid activation; no automatic paid retries."""
import argparse
import logging
import os
import signal
import threading
import time
from app.ai_worker import ProviderBatchFailed
from app.provider_budget import budget_available
from app.worker_extraction import process_one_resume_job
from app.worker_recovery import recover_abandoned_jobs
from app.worker_monitoring import inspect_worker_health

log = logging.getLogger('scalable-worker')


def check_configuration():
    for flag in ('RESUMEPILOT_ENABLE_WORKER_LOOP', 'RESUMEPILOT_ENABLE_AI_WORKER',
                 'RESUMEPILOT_ENABLE_OPENAI', 'RESUMEPILOT_POSTGRES_ENABLED'):
        if os.getenv(flag) != '1':
            raise RuntimeError('Worker not enabled.')
    if os.getenv('RESUMEPILOT_DATABASE_ENGINE') != 'postgres-rehearsal':
        raise RuntimeError('PostgreSQL required.')
    if os.getenv('RESUMEPILOT_TEST_BYPASS_AUTH') != '0':
        raise RuntimeError('Authentication bypass must be disabled.')
    if os.getenv('RESUMEPILOT_MALWARE_SCAN') != 'required':
        raise RuntimeError('Malware scanning required.')
    if not os.getenv('OPENAI_API_KEY') or not os.getenv('RESUMEPILOT_OPENAI_MODEL'):
        raise RuntimeError('Provider configuration missing.')
    if os.getenv('RESUMEPILOT_OPENAI_MODEL') != os.getenv('RESUMEPILOT_BUDGET_MODEL'):
        raise RuntimeError('Provider model does not match budget model.')
    # Validates the existing financial limits and database, without an API call.
    budget_available()


def run_service(stop, *, process=process_one_resume_job,
                recover=recover_abandoned_jobs, capacity=budget_available,
                health=inspect_worker_health, clock=time.monotonic):
    next_report = 0
    next_recovery = 0
    while not stop.is_set():
        now = clock()
        if now >= next_recovery:
            result = recover()
            if result['interrupted']:
                log.info('Recovered abandoned jobs: %s', result)
            next_recovery = now + 30
        if now >= next_report:
            log.info('Queue health: %s', health())
            next_report = now + 60
        if not capacity():
            log.warning('Provider budget unavailable; queued jobs not claimed.')
            stop.wait(30)
            continue
        if stop.is_set():
            break
        result = process(lease_seconds=600, stop_on_provider_failure=True)
        if result is False:
            stop.wait(2)
        elif result is not True:
            raise RuntimeError('Unexpected worker result.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-live', action='store_true')
    parser.add_argument('--check-only', action='store_true')
    args = parser.parse_args(argv)
    if not args.confirm_live and not args.check_only:
        parser.error('Explicit paid processing confirmation required.')
    logging.basicConfig(level=logging.INFO)
    try:
        check_configuration()
        if args.check_only:
            log.info('Worker configuration verified; no jobs claimed.')
            return 0
        stop = threading.Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stop.set())
        run_service(stop)
        return 0
    except ProviderBatchFailed:
        log.error('Provider error; settled current job and stopped. Inspect before restarting.')
        return 1
    except Exception:
        log.error('Worker stopped safely; inspect queue and configuration before restarting.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

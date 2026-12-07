"""Explicit bounded worker entry point; no automatic paid retries."""
import argparse
import signal
from app.worker_loop import run_worker
from app.worker_extraction import process_one_resume_job


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-live', action='store_true')
    parser.add_argument('--max-jobs', type=int, default=1, choices=range(1, 101))
    parser.add_argument('--max-idle', type=int, default=5, choices=range(1, 101))
    args = parser.parse_args(argv)
    if not args.confirm_live:
        parser.error('Explicit confirmation of paid processing required.')
    stopping = False
    def stop(signum, frame):
        nonlocal stopping
        stopping = True
    def process():
        if stopping:
            raise InterruptedError()
        return process_one_resume_job()
    previous = {}
    try:
        for sig in (signal.SIGINT, signal.SIGTERM):
            previous[sig] = signal.signal(sig, stop)
        completed = run_worker(max_jobs=args.max_jobs, max_idle=args.max_idle, process=process)
        print(f'Completed jobs: {completed}')
        return 0
    except InterruptedError:
        print('Worker stopped; inspect job status before restarting.')
        return 130
    except Exception:
        print('Worker failed; inspect job status before restarting.')
        return 1
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == '__main__':
    raise SystemExit(main())

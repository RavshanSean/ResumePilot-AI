#!/usr/bin/env python3
"""Create independent paid workers on the existing private ResumePilot networks."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

BACKEND = 'resumepilot-ai-backend-1'
PREFIX = 'resumepilot-ai-worker-'
LABEL = 'com.resumepilot.role=ai-worker'
ROOT = Path(__file__).resolve().parents[1]


def run(*args, **kw):
    return subprocess.run(args, check=True, cwd=ROOT, **kw)


def inspect(name):
    return json.loads(run('docker', 'inspect', name, capture_output=True, text=True).stdout)[0]


def resolve_provider_settings(env, worker_env):
    """Use the active HTTP provider model or the explicitly approved worker model."""
    sync_provider = env.get('AI_PROVIDER', 'ollama').lower()
    configured = worker_env.get('RESUMEPILOT_OPENAI_MODEL', '')
    if sync_provider == 'openai':
        # matcher.py uses OPENAI_MODEL, including its established default.
        sync_model = env.get('OPENAI_MODEL', 'gpt-4.1-nano')
        if configured and configured != sync_model:
            raise SystemExit('Worker and HTTP OpenAI models differ. No worker started.')
        worker_env['RESUMEPILOT_OPENAI_MODEL'] = sync_model
    elif not configured and worker_env.get('RESUMEPILOT_BUDGET_MODEL'):
        worker_env['RESUMEPILOT_OPENAI_MODEL'] = worker_env['RESUMEPILOT_BUDGET_MODEL']
    required = (
        'OPENAI_API_KEY', 'RESUMEPILOT_OPENAI_MODEL', 'RESUMEPILOT_BUDGET_MODEL',
        'RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT', 'RESUMEPILOT_OPENAI_CALL_CEILING_MICROUSD',
        'RESUMEPILOT_OPENAI_DAILY_MICROUSD', 'RESUMEPILOT_OPENAI_MONTHLY_MICROUSD',
    )
    missing = [key for key in required if not worker_env.get(key)]
    if missing:
        raise SystemExit('Missing provider/financial configuration: ' + ', '.join(missing))
    if worker_env.get('RESUMEPILOT_PAID_AI_STOP') == '1':
        raise SystemExit('Paid AI emergency stop is enabled. No worker started.')
    if worker_env['RESUMEPILOT_OPENAI_MODEL'] != worker_env['RESUMEPILOT_BUDGET_MODEL']:
        raise SystemExit('Provider/budget model mismatch. No worker started.')
    limits = {}
    for key in required[3:]:
        raw = worker_env[key]
        max_digits = 6 if key == 'RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT' else 12
        if not raw.isascii() or not raw.isdecimal() or len(raw) > max_digits or int(raw) < 1:
            raise SystemExit('Invalid configured limit: ' + key)
        limits[key] = int(raw)
    if limits['RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT'] > 100000:
        raise SystemExit('Invalid configured daily call limit.')
    return limits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--confirm-live', action='store_true')
    modes.add_argument('--check-config', action='store_true')
    modes.add_argument('--review-and-start', action='store_true')
    modes.add_argument('--stop', action='store_true')
    parser.add_argument('--workers', type=int, choices=range(1, 5), default=2)
    parser.add_argument('--backend', default=BACKEND, help='ResumePilot backend container name')
    args = parser.parse_args()
    names = run('docker', 'ps', '-a', '--filter', 'label='+LABEL,
                '--format', '{{.Names}}', capture_output=True, text=True).stdout.splitlines()
    if any(not n.startswith(PREFIX) for n in names):
        raise SystemExit('Unexpected worker name. No changes made.')
    if args.stop:
        if names:
            run('docker', 'stop', *names)
        print('Worker stop complete; backend and database untouched.')
        return
    if names and not args.check_config:
        raise SystemExit('Existing worker containers found; inspect/remove stopped workers before creating replacements.')
    backend = inspect(args.backend)
    if not backend['State']['Running']:
        raise SystemExit('ResumePilot backend must be running.')
    networks = list(backend['NetworkSettings']['Networks'])
    required = {'resumepilot-database-private', 'resumepilot-storage-clients', 'resumepilot-security'}
    if not required.issubset(networks) or 'resumepilot-storage-private' in networks:
        raise SystemExit('Backend network isolation must be corrected first.')
    if not any('parser' in n for n in networks):
        raise SystemExit('Private parser network not found.')
    egress = [n for n in networks if not inspect_network_internal(n)]
    if not egress:
        raise SystemExit('No application egress network found.')
    primary = next((n for n in egress if n.endswith('_default')), egress[0])
    env = dict(item.split('=', 1) for item in backend['Config']['Env'] if '=' in item)
    allowed = {
        'OPENAI_API_KEY', 'POSTGRES_USER', 'POSTGRES_PASSWORD', 'POSTGRES_DB', 'POSTGRES_HOST',
        'AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'AWS_SESSION_TOKEN', 'AWS_DEFAULT_REGION', 'AWS_REGION',
        'RESUMEPILOT_DATABASE', 'RESUMEPILOT_DATABASE_ENGINE', 'RESUMEPILOT_POSTGRES_ENABLED',
        'RESUMEPILOT_TEMP_STORAGE', 'RESUMEPILOT_TEMP_STORAGE_BACKEND',
        'RESUMEPILOT_SAVED_STORAGE_BACKEND', 'RESUMEPILOT_STORAGE_LIFECYCLE',
        'RESUMEPILOT_ENABLE_POST_COMPLETION', 'RESUMEPILOT_ENABLE_SAVED_RESUMES',
        'RESUMEPILOT_OPENAI_MODEL', 'RESUMEPILOT_BUDGET_MODEL',
        'RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT', 'RESUMEPILOT_PAID_AI_STOP',
        'RESUMEPILOT_OPENAI_CALL_CEILING_MICROUSD',
        'RESUMEPILOT_OPENAI_DAILY_MICROUSD', 'RESUMEPILOT_OPENAI_MONTHLY_MICROUSD',
        'RESUMEPILOT_S3_ENDPOINT', 'RESUMEPILOT_S3_BUCKET',
        'RESUMEPILOT_STORAGE_MIN_FREE_BYTES',
    }
    worker_env = {k: v for k, v in env.items() if k in allowed or k.startswith(('RESUMEPILOT_TEMP_USER_', 'RESUMEPILOT_TEMP_GLOBAL_', 'RESUMEPILOT_CLAMAV_', 'RESUMEPILOT_MALWARE_', 'RESUMEPILOT_S3_'))}
    worker_env.update(RESUMEPILOT_ENABLE_AI_WORKER='1', RESUMEPILOT_ENABLE_WORKER_LOOP='1',
                      RESUMEPILOT_ENABLE_OPENAI='1', RESUMEPILOT_TEST_BYPASS_AUTH='0',
                      RESUMEPILOT_MALWARE_SCAN='required', RESUMEPILOT_RECOVER_STALE_ON_STARTUP='0',
                      AWS_EC2_METADATA_DISABLED='true', PYTHONDONTWRITEBYTECODE='1')
    limits = resolve_provider_settings(env, worker_env)
    print('Approved worker model:', worker_env['RESUMEPILOT_OPENAI_MODEL'], flush=True)
    print('Daily attempt ceiling:', limits['RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT'], flush=True)
    for key, label in (
        ('RESUMEPILOT_OPENAI_CALL_CEILING_MICROUSD', 'Reserved USD per call'),
        ('RESUMEPILOT_OPENAI_DAILY_MICROUSD', 'Reserved USD per day'),
        ('RESUMEPILOT_OPENAI_MONTHLY_MICROUSD', 'Reserved USD per month'),
    ):
        print(f'{label}: {limits[key] / 1000000:.6f}', flush=True)
    print('Reservations use the configured cost estimate, not a provider-enforced bill cap.', flush=True)
    if worker_env.get('POSTGRES_DB') != 'resumepilot_cutover':
        raise SystemExit('Unexpected database. No worker started.')
    data = [m for m in backend['Mounts'] if m['Destination'] == '/data' and m['Type'] == 'volume' and m['RW']]
    if len(data) != 1:
        raise SystemExit('Expected one shared /data volume.')
    if any('\n' in v or '\r' in v or '\x00' in v for v in worker_env.values()):
        raise SystemExit('Invalid worker environment value.')
    if args.check_config:
        print('PASS: Existing runtime configuration; no provider calls or workers started.')
        return
    if args.review_and_start:
        if input('Authorize paid processing of queued and future staged jobs? Type START: ').strip() != 'START':
            print('Worker activation cancelled.')
            return
    sha = run('git', 'rev-parse', '--short', 'HEAD', capture_output=True, text=True).stdout.strip()
    if run('git', 'status', '--porcelain', capture_output=True, text=True).stdout:
        raise SystemExit('Commit worker source before deployment.')
    image = 'resumepilot-ai-worker:'+sha
    run('docker', 'build', '-t', image, '-f', 'backend/Dockerfile.deploy', 'backend')
    private = Path.home() / 'ResumePilot-Private'
    created = []
    try:
        with tempfile.NamedTemporaryFile(mode='w', dir=private, prefix='.worker-env-', delete=True) as f:
            os.chmod(f.name, 0o600)
            for key, value in worker_env.items():
                f.write(key+'='+value+'\n')
            f.flush()
            common = ['--env-file', f.name, '--network', primary, '--read-only',
                      '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
                      '--memory', '768m', '--cpus', '1', '--pids-limit', '64',
                      '--tmpfs', '/tmp:rw,noexec,nosuid,size=64m',
                      '--mount', 'type=volume,source='+data[0]['Name']+',target=/data',
                      '--log-opt', 'max-size=5m', '--log-opt', 'max-file=3']
            # Check the exact runtime image and networks without a paid call.
            probe = PREFIX+'preflight'
            run('docker', 'create', '--name', probe, *common, image,
                'python', '-B', '-m', 'app.scalable_worker', '--check-only')
            created.append(probe)
            for net in networks:
                if net != primary:
                    run('docker', 'network', 'connect', net, probe)
            run('docker', 'start', '-a', probe)
            if inspect(probe)['State']['ExitCode'] != 0:
                raise RuntimeError('Worker configuration verification failed.')
            run('docker', 'rm', probe)
            created.remove(probe)
            for index in range(1, args.workers+1):
                name = PREFIX+str(index)
                run('docker', 'create', '--name', name, '--label', LABEL,
                    '--restart', 'no', '--stop-timeout', '1800', *common, image,
                    'python', '-B', '-m', 'app.scalable_worker', '--confirm-live')
                created.append(name)
                for net in networks:
                    if net != primary:
                        run('docker', 'network', 'connect', net, name)
            run('docker', 'start', *created)
            time.sleep(3)
            if not all(inspect(name)['State']['Running'] for name in created):
                raise RuntimeError('A worker stopped during initial startup.')
    except BaseException:
        for name in created:
            subprocess.run(['docker','rm','-f',name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        raise
    print(f'{args.workers} independent paid workers running. No ports published.')


def inspect_network_internal(name):
    return json.loads(run('docker','network','inspect',name,capture_output=True,text=True).stdout)[0]['Internal']


if __name__ == '__main__':
    main()

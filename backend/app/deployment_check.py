"""Offline configuration preflight; never starts workers or calls providers."""
import os
from pathlib import Path


def configuration_issues(env=None):
    env = os.environ if env is None else env
    issues = []
    for name in ('RESUMEPILOT_DATABASE', 'RESUMEPILOT_TEMP_STORAGE'):
        value = env.get(name, '')
        if not value or not Path(value).is_absolute():
            issues.append(f'{name} must be an explicit absolute path.')
    for name in ('RESUMEPILOT_TEST_BYPASS_AUTH', 'RESUMEPILOT_RECOVER_STALE_ON_STARTUP'):
        if env.get(name) == '1':
            issues.append(f'{name} must be disabled.')
    for name in ('RESUMEPILOT_ENABLE_OPENAI', 'RESUMEPILOT_ENABLE_AI_WORKER', 'RESUMEPILOT_ENABLE_WORKER_LOOP', 'RESUMEPILOT_ENABLE_BULK_SCHEDULER'):
        if env.get(name) == '1':
            issues.append(f'{name} must remain disabled during staging preparation.')
    return issues


def production_issues(env=None):
    """Offline checks for the intended bulk-processing configuration only."""
    env = os.environ if env is None else env
    issues = []
    for name in ('RESUMEPILOT_DATABASE', 'RESUMEPILOT_TEMP_STORAGE'):
        value = env.get(name, '')
        if not value or not Path(value).is_absolute():
            issues.append(f'{name} must be an explicit absolute path.')
    for name in ('RESUMEPILOT_TEST_BYPASS_AUTH', 'RESUMEPILOT_RECOVER_STALE_ON_STARTUP', 'RESUMEPILOT_ENABLE_RECOVERY_SWEEP'):
        if env.get(name, '0') != '0':
            issues.append(f'{name} must be disabled.')
    for name in ('RESUMEPILOT_ENABLE_OPENAI', 'RESUMEPILOT_ENABLE_AI_WORKER', 'RESUMEPILOT_ENABLE_WORKER_LOOP', 'RESUMEPILOT_ENABLE_BULK_UPLOAD', 'RESUMEPILOT_ENABLE_BULK_SCHEDULER', 'RESUMEPILOT_ENABLE_LIBRARY', 'RESUMEPILOT_ENABLE_SAVED_RESUMES', 'RESUMEPILOT_ENABLE_POST_COMPLETION'):
        if env.get(name) != '1':
            issues.append(f'{name} must be enabled for the intended workflow.')
    for name in ('OPENAI_API_KEY', 'RESUMEPILOT_OPENAI_MODEL'):
        if not env.get(name, '').strip():
            issues.append(f'{name} must be configured.')
    raw = env.get('RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT', '')
    if not (raw.isascii() and raw.isdecimal() and len(raw) <= 6 and 1 <= int(raw) <= 100000):
        issues.append('RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT must be between 1 and 100000.')
    return issues


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--production", action="store_true")
    args = parser.parse_args()
    issues = production_issues() if args.production else configuration_issues()
    for issue in issues:
        print(issue)
    print('Configuration preflight only; not a production readiness certification.')
    return int(bool(issues))


if __name__ == '__main__':
    raise SystemExit(main())

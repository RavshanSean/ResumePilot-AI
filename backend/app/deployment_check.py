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


def main():
    issues = configuration_issues()
    for issue in issues:
        print(issue)
    print('Configuration preflight only; not a production readiness certification.')
    return int(bool(issues))


if __name__ == '__main__':
    raise SystemExit(main())

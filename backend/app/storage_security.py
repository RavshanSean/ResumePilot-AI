"""Offline POSIX storage permission checks; not encryption verification."""
import os
import stat
from pathlib import Path


def storage_issues(env=None):
    env = os.environ if env is None else env
    issues = []
    for name in ('RESUMEPILOT_DATABASE', 'RESUMEPILOT_TEMP_STORAGE'):
        raw = env.get(name, '')
        if not raw or not Path(raw).is_absolute():
            issues.append(name + ': explicit absolute path required.')
            continue
        path = Path(raw)
        directory = path.parent if name == 'RESUMEPILOT_DATABASE' else path
        try:
            if any(p.is_symlink() for p in (path, *path.parents)):
                issues.append(name + ': symbolic links are not allowed.')
                continue
            info = directory.stat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                issues.append(name + ': private service-owned directory required.')
            if name == 'RESUMEPILOT_DATABASE':
                for suffix in ('', '-wal', '-shm', '-journal'):
                    target = Path(str(path) + suffix)
                    if target.is_symlink():
                        issues.append(name + ': database symlink detected.')
                    elif target.exists():
                        info = target.stat()
                        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
                            issues.append(name + ': private regular database files required.')
        except OSError:
            issues.append(name + ': storage path unavailable.')
    return issues


def main():
    issues = storage_issues()
    for issue in issues:
        print(issue)
    print('Permission check only. Encryption must be verified separately.')
    return int(bool(issues))


if __name__ == '__main__':
    raise SystemExit(main())

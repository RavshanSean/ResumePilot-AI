"""Isolated SQLite exercise of atomic claims; no customer DB or S3 calls."""
import sqlite3
from unittest.mock import patch
import pytest
from app import storage_deletion_worker as worker

@pytest.fixture
def queue(tmp_path, monkeypatch):
    path = tmp_path / 'claim.sqlite'
    monkeypatch.setenv('RESUMEPILOT_DATABASE_ENGINE', 'sqlite')
    monkeypatch.setenv('RESUMEPILOT_DATABASE', str(path))
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE temporary_resume_files(file_id TEXT PRIMARY KEY);
            CREATE TABLE storage_deletion_queue(
              file_id TEXT PRIMARY KEY,
              storage_backend TEXT NOT NULL,
              created_at INTEGER NOT NULL,
              attempts INTEGER NOT NULL DEFAULT 0,
              next_attempt_at INTEGER NOT NULL,
              claim_token TEXT,
              lease_until INTEGER
            );
        ''')
    return path

def add(path, fid, *, backend='local', now=100):
    with sqlite3.connect(path) as db:
        db.execute('INSERT INTO storage_deletion_queue(file_id,storage_backend,created_at,next_attempt_at) VALUES(?,?,?,?)',
                   (fid, backend, now, now))

def rows(path):
    with sqlite3.connect(path) as db:
        return db.execute('SELECT file_id,attempts,next_attempt_at,claim_token,lease_until FROM storage_deletion_queue ORDER BY file_id').fetchall()

def test_claim_is_consumed_once(queue):
    fid = 'a' * 48
    add(queue, fid)
    with patch.object(worker, 'remove_file') as remove:
        assert worker.process_deletions(now=100)['deleted'] == 1
        assert worker.process_deletions(now=100)['deleted'] == 0
    remove.assert_called_once_with(fid, 'local')
    assert rows(queue) == []

def test_failure_backoff_survives_and_retries(queue):
    fid = 'b' * 48
    add(queue, fid)
    with patch.object(worker, 'remove_file', side_effect=OSError('unavailable')):
        assert worker.process_deletions(now=100)['retried'] == 1
    assert rows(queue) == [(fid, 1, 130, None, None)]
    with patch.object(worker, 'remove_file') as remove:
        assert worker.process_deletions(now=129)['deleted'] == 0
        assert worker.process_deletions(now=130)['deleted'] == 1
    remove.assert_called_once_with(fid, 'local')

def test_active_metadata_prevents_claim(queue):
    fid = 'c' * 48
    add(queue, fid)
    with sqlite3.connect(queue) as db:
        db.execute('INSERT INTO temporary_resume_files VALUES(?)', (fid,))
    with patch.object(worker, 'remove_file') as remove:
        assert worker.process_deletions(now=100)['deleted'] == 0
    remove.assert_not_called()
    assert len(rows(queue)) == 1

def test_unexpired_lease_blocks_competitor(queue):
    fid = 'd' * 48
    add(queue, fid)
    with sqlite3.connect(queue) as db:
        db.execute('UPDATE storage_deletion_queue SET claim_token=?,lease_until=? WHERE file_id=?',
                   ('other-worker', 150, fid))
    with patch.object(worker, 'remove_file') as remove:
        assert worker.process_deletions(now=100)['deleted'] == 0
        assert worker.process_deletions(now=150)['deleted'] == 1
    remove.assert_called_once_with(fid, 'local')

def test_stale_worker_cannot_ack_new_claim(queue):
    fid = 'e' * 48
    add(queue, fid)
    def stolen(_fid, _backend):
        with sqlite3.connect(queue) as db:
            db.execute('UPDATE storage_deletion_queue SET claim_token=?,lease_until=? WHERE file_id=?',
                       ('new-owner', 999, fid))
    with patch.object(worker, 'remove_file', side_effect=stolen):
        result = worker.process_deletions(now=100)
    assert result['deleted'] == 0 and result['skipped'] == 1
    assert len(rows(queue)) == 1

def test_two_threads_do_not_claim_same_item(queue):
    import concurrent.futures
    fid = 'f' * 48
    add(queue, fid)
    with patch.object(worker, 'remove_file') as remove:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(lambda _: worker.process_deletions(now=100), range(2)))
    assert sum(item['deleted'] for item in result) == 1
    remove.assert_called_once_with(fid, 'local')
    assert rows(queue) == []

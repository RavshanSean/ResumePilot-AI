"""S3 temporary-file adapter tests; never connect to a real server."""
from unittest.mock import Mock
import hashlib
import pytest
from app import temporary_storage as tmp
from app.auth import connection
from test_async_failure_recovery import environment


def test_unrecognized_mode_fails_closed(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_TEMP_STORAGE_BACKEND', 'invalid')
    with pytest.raises(RuntimeError, match='Unsupported'):
        tmp.storage_backend()


def test_s3_owner_read_delete_and_integrity(environment, monkeypatch):
    _, uid, _, _ = environment
    monkeypatch.setenv('RESUMEPILOT_TEMP_STORAGE_BACKEND', 's3')
    data=b'synthetic-object-storage-bytes'
    svc=Mock()
    svc.read_object.return_value=data
    monkeypatch.setattr(tmp, '_s3', lambda: svc)
    fid=tmp.store_resume(uid,'resume.pdf',data)
    svc.put_object.assert_called_once_with(fid,data)
    assert tmp.read_resume(uid,fid)[0]=='resume.pdf'
    svc.read_object.assert_called_once_with(fid,len(data),hashlib.sha256(data).hexdigest())
    with pytest.raises(FileNotFoundError):
        tmp.read_resume('another-user',fid)
    assert tmp.delete_resume('another-user',fid) is False
    svc.delete_object.assert_not_called()
    assert tmp.delete_resume(uid,fid) is True
    svc.delete_object.assert_called_once_with(fid)
    assert tmp.delete_resume(uid,fid) is False


def test_s3_database_failure_cleans_object(environment,monkeypatch):
    _,uid,_,_=environment
    monkeypatch.setenv('RESUMEPILOT_TEMP_STORAGE_BACKEND','s3')
    svc=Mock()
    monkeypatch.setattr(tmp,'_s3',lambda:svc)
    with pytest.raises(Exception):
        tmp.store_resume('missing-owner','resume.pdf',b'synthetic-data')
    svc.put_object.assert_called_once()
    svc.delete_object.assert_called_once()


def test_s3_delete_failure_leaves_orphan_for_reconciliation(environment,monkeypatch):
    _,uid,_,_=environment
    monkeypatch.setenv('RESUMEPILOT_TEMP_STORAGE_BACKEND','s3')
    svc=Mock()
    monkeypatch.setattr(tmp,'_s3',lambda:svc)
    fid=tmp.store_resume(uid,'resume.pdf',b'synthetic-data')
    svc.delete_object.side_effect=OSError('storage unavailable')
    with pytest.raises(OSError):
        tmp.delete_resume(uid,fid)
    with connection() as db:
        assert db.execute('SELECT 1 FROM temporary_resume_files WHERE file_id=?',(fid,)).fetchone() is None


def test_s3_expiry_cleanup_not_silently_local(environment,monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_TEMP_STORAGE_BACKEND','s3')
    with pytest.raises(RuntimeError,match='requires storage-location migration'):
        tmp.cleanup_expired()

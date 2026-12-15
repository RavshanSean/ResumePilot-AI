import pytest
from unittest.mock import patch
from app import storage_deletion_worker as worker


def test_local_deletion(tmp_path):
    fid = "a" * 48
    target = tmp_path / (fid + ".upload")
    target.write_bytes(b"synthetic resume")

    with patch.object(worker, "storage_root", return_value=tmp_path):
        worker.remove_file(fid, "local")
        assert not target.exists()
        worker.remove_file(fid, "local")


def test_s3_deletion():
    fid = "b" * 48

    with patch("app.object_storage.delete_object") as delete:
        worker.remove_file(fid, "s3")
        delete.assert_called_once_with(fid)


def test_invalid_backend():
    with pytest.raises(ValueError):
        worker.remove_file("c" * 48, "invalid")


def test_invalid_limit():
    for limit in (0, -1, 1001, True):
        with pytest.raises(ValueError):
            worker.process_deletions(limit=limit)

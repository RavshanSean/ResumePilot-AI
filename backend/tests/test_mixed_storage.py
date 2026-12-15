from unittest.mock import Mock
from app import temporary_storage as storage
from test_async_failure_recovery import environment


def test_mixed_storage_switch(environment, monkeypatch):
    _, uid, _, _ = environment

    monkeypatch.setenv(
        "RESUMEPILOT_TEMP_STORAGE_BACKEND", "local"
    )

    local_id = storage.store_resume(
        uid, "local.pdf", b"local-resume"
    )

    service = Mock()
    service.read_object.return_value = b"s3-resume"

    monkeypatch.setattr(storage, "_s3", lambda: service)

    monkeypatch.setenv(
        "RESUMEPILOT_TEMP_STORAGE_BACKEND", "s3"
    )

    s3_id = storage.store_resume(
        uid, "remote.pdf", b"s3-resume"
    )

    assert storage.read_resume(uid, local_id)[1] == b"local-resume"

    monkeypatch.setenv(
        "RESUMEPILOT_TEMP_STORAGE_BACKEND", "local"
    )

    assert storage.read_resume(uid, s3_id)[1] == b"s3-resume"

    assert storage.delete_resume(uid, s3_id)
    service.delete_object.assert_called_once_with(s3_id)

    assert storage.delete_resume(uid, local_id)

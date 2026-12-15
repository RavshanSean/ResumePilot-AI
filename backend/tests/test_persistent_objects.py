import hashlib
import io
from unittest.mock import Mock

import pytest

from app import persistent_objects as storage


FID = "a" * 48


@pytest.fixture
def service(monkeypatch):
    mock = Mock()

    monkeypatch.setattr(storage, "client", lambda: mock)
    monkeypatch.setattr(storage, "bucket", lambda: "private")

    return mock


def test_persistent_namespace():
    assert storage.object_key(FID) == "saved/" + FID


def test_invalid_identifier():
    with pytest.raises(ValueError):
        storage.object_key("../private")


def test_upload_original(service):
    data = b"synthetic resume"

    digest = storage.put_original(FID, data)

    assert digest == hashlib.sha256(data).hexdigest()
    assert service.put_object.call_args.kwargs["Key"] == "saved/" + FID


def test_read_original(service):
    data = b"synthetic resume"

    service.get_object.return_value = {
        "ContentLength": len(data),
        "Body": io.BytesIO(data),
    }

    assert storage.read_original(
        FID,
        len(data),
        hashlib.sha256(data).hexdigest()
    ) == data


def test_corrupted_original(service):
    data = b"corrupted"

    service.get_object.return_value = {
        "ContentLength": len(data),
        "Body": io.BytesIO(data),
    }

    with pytest.raises(OSError):
        storage.read_original(FID, len(data), "0" * 64)


def test_delete_original(service):
    storage.delete_original(FID)

    service.delete_object.assert_called_once_with(
        Bucket="private",
        Key="saved/" + FID
    )

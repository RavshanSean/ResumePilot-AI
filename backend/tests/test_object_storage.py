import hashlib
import io
from unittest.mock import Mock

import pytest
from app import object_storage as storage

FILE_ID = "a" * 48
DATA = b"synthetic resume"
DIGEST = hashlib.sha256(DATA).hexdigest()


@pytest.fixture
def mock_client(monkeypatch):
    mock = Mock()
    monkeypatch.setattr(storage, "client", lambda: mock)
    monkeypatch.setenv("RESUMEPILOT_S3_BUCKET", "test-private")
    return mock


@pytest.mark.parametrize("value", [
    "../secret", "/etc/passwd", "", None, "a" * 49
])
def test_invalid_identifiers(value):
    with pytest.raises(ValueError):
        storage.object_key(value)


def test_valid_identifier():
    assert storage.object_key(FILE_ID) == "temporary/" + FILE_ID


@pytest.mark.parametrize("data", [
    b"", "invalid", b"x" * (storage.MAX_BYTES + 1)
])
def test_invalid_upload(data):
    with pytest.raises(ValueError):
        storage.put_object(FILE_ID, data)


def test_upload(mock_client):
    assert storage.put_object(FILE_ID, DATA) == DIGEST
    mock_client.put_object.assert_called_once()


def test_download(mock_client):
    mock_client.get_object.return_value = {
        "ContentLength": len(DATA),
        "Body": io.BytesIO(DATA),
    }
    assert storage.read_object(FILE_ID, len(DATA), DIGEST) == DATA


def test_corruption_rejected(mock_client):
    mock_client.get_object.return_value = {
        "ContentLength": len(DATA),
        "Body": io.BytesIO(DATA),
    }
    with pytest.raises(OSError):
        storage.read_object(FILE_ID, len(DATA), "0" * 64)


def test_size_mismatch(mock_client):
    mock_client.get_object.return_value = {
        "ContentLength": len(DATA),
        "Body": io.BytesIO(DATA),
    }
    with pytest.raises(OSError):
        storage.read_object(FILE_ID, len(DATA) + 1, DIGEST)


def test_delete(mock_client):
    storage.delete_object(FILE_ID)
    mock_client.delete_object.assert_called_once_with(
        Bucket="test-private",
        Key="temporary/" + FILE_ID,
    )

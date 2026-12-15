"""Private persistent resume objects with integrity verification."""

import hashlib
import re

from app.object_storage import client, bucket, MAX_BYTES


def object_key(file_id):
    if not isinstance(file_id, str):
        raise ValueError("Invalid file identifier")

    if not re.fullmatch(r"[0-9a-f]{48}", file_id):
        raise ValueError("Invalid file identifier")

    return "saved/" + file_id


def put_original(file_id, data):
    if not isinstance(data, bytes):
        raise ValueError("Invalid resume data")

    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Invalid resume size")

    digest = hashlib.sha256(data).hexdigest()

    client().put_object(
        Bucket=bucket(),
        Key=object_key(file_id),
        Body=data,
        ContentType="application/octet-stream",
        Metadata={"sha256": digest},
    )

    return digest


def read_original(file_id, expected_size, expected_digest):
    if not 0 < expected_size <= MAX_BYTES:
        raise ValueError("Invalid expected size")

    response = client().get_object(
        Bucket=bucket(),
        Key=object_key(file_id),
    )

    body = response["Body"]

    try:
        if response["ContentLength"] != expected_size:
            raise OSError("Original size mismatch")

        data = body.read(MAX_BYTES + 1)
    finally:
        body.close()

    if len(data) != expected_size:
        raise OSError("Original size mismatch")

    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise OSError("Original integrity verification failed")

    return data


def delete_original(file_id):
    client().delete_object(
        Bucket=bucket(),
        Key=object_key(file_id),
    )

"""Private S3-compatible storage with integrity verification."""

import hashlib
import os
import re
from functools import lru_cache

import boto3
from botocore.config import Config

MAX_BYTES = 10 * 1024 * 1024


@lru_cache(maxsize=1)
def client():
    return boto3.client(
        "s3",
        endpoint_url=os.environ["RESUMEPILOT_S3_ENDPOINT"],
        config=Config(
            connect_timeout=5,
            read_timeout=20,
            retries={"max_attempts": 2},
            s3={"addressing_style": "path"},
        ),
    )


def bucket():
    return os.environ["RESUMEPILOT_S3_BUCKET"]


def object_key(file_id):
    if not isinstance(file_id, str):
        raise ValueError("Invalid file identifier")
    if not re.fullmatch(r"[0-9a-f]{48}", file_id):
        raise ValueError("Invalid file identifier")
    return "temporary/" + file_id


def put_object(file_id, data):
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Invalid file size")

    digest = hashlib.sha256(data).hexdigest()

    client().put_object(
        Bucket=bucket(),
        Key=object_key(file_id),
        Body=data,
        ContentType="application/octet-stream",
        Metadata={"sha256": digest},
    )

    return digest


def read_object(file_id, expected_size, expected_sha256):
    if not 0 < expected_size <= MAX_BYTES:
        raise ValueError("Invalid expected size")

    response = client().get_object(
        Bucket=bucket(),
        Key=object_key(file_id),
    )

    body = response["Body"]

    try:
        if response["ContentLength"] != expected_size:
            raise OSError("Object size mismatch")
        data = body.read(MAX_BYTES + 1)
    finally:
        body.close()

    if len(data) != expected_size:
        raise OSError("Object size mismatch")

    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise OSError("Object integrity verification failed")

    return data


def delete_object(file_id):
    client().delete_object(
        Bucket=bucket(),
        Key=object_key(file_id),
    )

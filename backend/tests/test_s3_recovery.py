from contextlib import contextmanager
from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

from app import s3_recovery as recovery


def setup_recovery(monkeypatch, live=False):
    fid = "a" * 48
    service = Mock()

    service.get_paginator.return_value.paginate.side_effect = [
        [{
            "Contents": [{
                "Key": "temporary/" + fid,
                "LastModified": datetime(
                    2020, 1, 1, tzinfo=timezone.utc
                ),
            }]
        }],
        [{"Contents": []}],
    ]

    db = Mock()

    def execute(query, params=()):
        cursor = Mock()

        if "FROM temporary_resume_files" in query:
            cursor.fetchone.return_value = (1,) if live else None
        else:
            cursor.fetchone.return_value = None

        return cursor

    db.execute.side_effect = execute

    @contextmanager
    def connection():
        yield db

    monkeypatch.setattr(recovery, "connection", connection)
    monkeypatch.setattr(recovery, "client", lambda: service)
    monkeypatch.setattr(recovery, "bucket", lambda: "private")

    return service


def test_requires_offline_confirmation():
    with pytest.raises(ValueError):
        recovery.reconcile_s3()


def test_preview_never_deletes(monkeypatch):
    service = setup_recovery(monkeypatch)

    result = recovery.reconcile_s3(
        maintenance_confirmed=True
    )

    assert result["orphans"] == 1
    assert result["removed"] == 0
    service.delete_object.assert_not_called()


def test_live_objects_protected(monkeypatch):
    service = setup_recovery(monkeypatch, live=True)

    result = recovery.reconcile_s3(
        maintenance_confirmed=True,
        dry_run=False,
    )

    assert result["protected"] == 1
    service.delete_object.assert_not_called()


def test_abandoned_object_removed(monkeypatch):
    service = setup_recovery(monkeypatch)

    result = recovery.reconcile_s3(
        maintenance_confirmed=True,
        dry_run=False,
    )

    assert result["removed"] == 1
    service.delete_object.assert_called_once()

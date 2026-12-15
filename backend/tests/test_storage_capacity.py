from unittest.mock import patch, MagicMock
from app.storage_capacity import capacity_report


def test_capacity_aggregate():
    with patch("app.storage_capacity.connection") as connection, patch("app.storage_capacity.storage_root"), patch("app.storage_capacity.shutil.disk_usage") as disk:
        db = connection.return_value.__enter__.return_value
        db.execute.return_value.fetchone.side_effect = [(2, 100), (3, 200), (4, 5)]
        disk.return_value = MagicMock(total=1000, free=600)
        report = capacity_report()
        assert report["temporary_bytes"] == 100
        assert report["saved_bytes"] == 200
        assert report["pending_deletions"] == 4
        assert report["maximum_deletion_attempts"] == 5
        assert report["local_disk_free"] == 600

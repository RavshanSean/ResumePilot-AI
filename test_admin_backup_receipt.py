import json
import tempfile
import unittest
from pathlib import Path
from admin_alert_worker import daily_backup_status

class BackupReceiptTests(unittest.TestCase):
    def test_fresh_stale_missing_and_invalid(self):
        now = 2000000000
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "latest.json"

            def write(age, free=80):
                p.write_text(json.dumps({
                    "created_at": now - age,
                    "bytes": 1024,
                    "free_percent": free,
                }))

            self.assertEqual(daily_backup_status(p, now)["status"], "Unavailable")
            write(24 * 3600)
            self.assertEqual(daily_backup_status(p, now)["status"], "OK")
            write(27 * 3600)
            self.assertEqual(daily_backup_status(p, now)["status"], "WARNING")
            write(3600, 10)
            self.assertEqual(daily_backup_status(p, now)["status"], "WARNING")
            p.write_text("{}")
            self.assertEqual(daily_backup_status(p, now)["status"], "Unavailable")

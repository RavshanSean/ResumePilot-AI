import os
import sqlite3
import unittest
from unittest.mock import patch
from admin_email_alerts import email_payload, reserve

class AlertTests(unittest.TestCase):
    def test_fixed_template(self):
        with patch.dict(os.environ, {
            "EMAILJS_SERVICE_ID": "test-service",
            "EMAILJS_TEMPLATE_ID": "support-template",
            "EMAILJS_ACCOUNT_TEMPLATE_ID": "account-template",
            "EMAILJS_PUBLIC_KEY": "test-public",
            "EMAILJS_PRIVATE_KEY": "test-private",
            "RESUMEPILOT_ALERT_OPERATOR_EMAIL": "operator@example.com",
        }, clear=True):
            payload = email_payload(["Test"])
            self.assertEqual(payload["template_id"], "support-template")
            self.assertNotIn("to_email", payload["template_params"])
            os.environ["EMAILJS_TEMPLATE_ID"] = "account-template"
            with self.assertRaises(RuntimeError):
                email_payload(["Test"])

    def test_notification_cooldown(self):
        with sqlite3.connect(":memory:") as db:
            now = 2000000000
            self.assertFalse(reserve(db, [], now))
            self.assertTrue(reserve(db, ["Test"], now))
            self.assertFalse(reserve(db, ["Test"], now + 60))

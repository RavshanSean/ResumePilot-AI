from app.auth import connection
from app.support_tickets import create_ticket, set_delivery


def test_ticket_persistence(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "RESUMEPILOT_DATABASE",
        str(tmp_path / "support.sqlite")
    )

    ticket = create_ticket(
        {"id": "test-user", "email": "test@example.invalid"},
        "Technical problem",
        "Test subject",
        "Test message"
    )

    with connection() as db:
        row = db.execute(
            "SELECT * FROM support_tickets WHERE id=?",
            (ticket,)
        ).fetchone()

        assert row["status"] == "Open"
        assert row["priority"] == "Normal"
        assert row["delivery"] == "pending"
        assert row["message"] == "Test message"


def test_delivery_history(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "RESUMEPILOT_DATABASE",
        str(tmp_path / "support.sqlite")
    )

    ticket = create_ticket(
        {"id": "test-user", "email": "test@example.invalid"},
        "Other", "Test", "Test message"
    )

    set_delivery(ticket, "failed")

    with connection() as db:
        assert db.execute(
            "SELECT delivery FROM support_tickets WHERE id=?",
            (ticket,)
        ).fetchone()[0] == "failed"

        assert db.execute(
            "SELECT COUNT(*) FROM support_ticket_events WHERE ticket_id=?",
            (ticket,)
        ).fetchone()[0] == 2

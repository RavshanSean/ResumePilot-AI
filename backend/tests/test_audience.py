from app import audience
from app.auth import connection


def test_repeat_views_and_heartbeat(tmp_path, monkeypatch):
    monkeypatch.setenv("RESUMEPILOT_DATABASE_ENGINE", "sqlite")
    monkeypatch.setenv("RESUMEPILOT_DATABASE", str(tmp_path / "test.db"))

    audience.initialize_audience()

    browser = "a" * 64
    now = 1700000000

    audience.record(browser, "direct", "view", now)
    audience.record(browser, "direct", "view", now + 10)
    audience.record(browser, "direct", "heartbeat", now + 20)

    with connection() as db:
        assert db.execute("SELECT views FROM audience_daily").fetchone()[0] == 2
        assert db.execute("SELECT browsers FROM audience_counts").fetchone()[0] == 1

        db.execute("UPDATE audience_daily SET views=8639")

    audience.record(browser, "direct", "view", now + 30)
    audience.record(browser, "direct", "view", now + 40)

    with connection() as db:
        assert db.execute("SELECT views FROM audience_daily").fetchone()[0] == 8640

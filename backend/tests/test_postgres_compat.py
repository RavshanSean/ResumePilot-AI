import pytest

from app.postgres_compat import (
    CompatibleRow,
    translate_statement,
)


def test_named_and_positional_rows():
    row = CompatibleRow(["id", "balance"], ["test", 5])
    assert row[0] == "test"
    assert row["balance"] == 5
    assert dict(row) == {"id": "test", "balance": 5}


def test_parameters():
    assert translate_statement(
        "SELECT * FROM users WHERE id=?"
    ) == "SELECT * FROM users WHERE id=%s"


def test_quoted_question_mark():
    assert translate_statement(
        "SELECT '?' WHERE id=?"
    ) == "SELECT '?' WHERE id=%s"


def test_transaction_lock():
    assert translate_statement(
        "BEGIN IMMEDIATE"
    ) == "SELECT pg_advisory_xact_lock(73482019)"


def test_ignore_conflict():
    assert translate_statement(
        "INSERT OR IGNORE INTO accounts VALUES (?)"
    ) == (
        "INSERT INTO accounts VALUES (%s)"
        " ON CONFLICT DO NOTHING"
    )


@pytest.mark.parametrize("statement", [
    "PRAGMA table_info(users)",
    "INSERT OR REPLACE INTO accounts VALUES (?)",
])
def test_unsupported_sql_fails_closed(statement):
    with pytest.raises(NotImplementedError):
        translate_statement(statement)


def test_postgres_literal_percent():
    from app.postgres_compat import translate_statement

    assert translate_statement(
        "SELECT * FROM logs WHERE route LIKE '/api/auth/%' AND id=?"
    ) == (
        "SELECT * FROM logs WHERE route LIKE '/api/auth/%%' AND id=%s"
    )


def test_postgres_percent_operator():
    from app.postgres_compat import translate_statement

    assert translate_statement(
        "SELECT 10 % 3"
    ) == "SELECT 10 %% 3"


def test_sqlite_style_row_unpacking():
    row = CompatibleRow(["position", "file_id"], [1, "test"])
    position, file_id = row

    assert position == 1
    assert file_id == "test"
    assert tuple(row) == (1, "test")
    assert dict(row) == {"position": 1, "file_id": "test"}
    assert row["file_id"] == "test"

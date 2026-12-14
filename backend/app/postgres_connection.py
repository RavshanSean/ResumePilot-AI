"""Explicit PostgreSQL connection and transaction foundation."""

import os
from contextlib import contextmanager

import psycopg
from psycopg import sql
from psycopg.rows import dict_row


def configuration():
    required = (
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_DB",
    )

    if any(not os.getenv(key) for key in required):
        raise RuntimeError("PostgreSQL configuration incomplete.")

    return {
        "host": os.getenv(
            "POSTGRES_HOST", "resumepilot-postgres"
        ),
        "port": 5432,
        "dbname": os.environ["POSTGRES_DB"],
        "user": os.environ["POSTGRES_USER"],
        "password": os.environ["POSTGRES_PASSWORD"],
        "connect_timeout": 5,
        "application_name": "resumepilot",
    }


@contextmanager
def postgres_connection(
    schema="migration_rehearsal",
    write=False,
):
    if os.getenv("RESUMEPILOT_POSTGRES_ENABLED") != "1":
        raise RuntimeError("PostgreSQL integration disabled.")

    with psycopg.connect(
        **configuration(),
        row_factory=dict_row,
    ) as db:
        with db.transaction():
            db.execute(
                "SET LOCAL statement_timeout = '30s'"
            )
            db.execute(
                "SET LOCAL lock_timeout = '10s'"
            )

            if not write:
                db.execute("SET TRANSACTION READ ONLY")

            db.execute(
                sql.SQL("SET LOCAL search_path TO {}, pg_catalog")
                .format(sql.Identifier(schema))
            )

            if write:
                db.execute(
                    "SELECT pg_advisory_xact_lock(%s)",
                    (73482019,)
                )

            yield db


def database_health():
    with postgres_connection() as db:
        row = db.execute(
            "SELECT current_database() AS name, "
            "current_schema() AS schema"
        ).fetchone()

        return {
            "database": row["name"],
            "schema": row["schema"],
            "healthy": True,
        }

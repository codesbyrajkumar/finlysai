import sqlite3

import pytest

from finlysai.config import (
    DUCKDB_PATH,
    SQLITE_PATH,
    get_customer_config,
    get_settings,
)
from finlysai.database import (
    analytical_connection,
    initialize_databases,
    operational_connection,
)


@pytest.fixture(scope="module", autouse=True)
def setup_databases():
    initialize_databases()


def test_customer_configuration():
    config = get_customer_config()
    assert config["customer"]["id"] == "mindbank"
    assert config["customer"]["fictional"] is True
    assert config["customer"]["currency"] == "INR"


def test_resource_limits():
    settings = get_settings()
    assert settings.max_llm_requests == 6
    assert settings.max_sql_rows == 200
    assert settings.embedding_batch_size <= 16


def test_database_files():
    assert DUCKDB_PATH.exists()
    assert SQLITE_PATH.exists()


def test_duckdb_connection():
    with analytical_connection() as connection:
        assert connection.execute("SELECT 1").fetchone() == (1,)


def test_sqlite_tables():
    with operational_connection() as connection:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()

    tables = {row["name"] for row in rows}

    assert {
        "workflows",
        "approvals",
        "cases",
        "executions",
        "audit_events",
    }.issubset(tables)


def test_sqlite_foreign_keys():
    with operational_connection() as connection:
        result = connection.execute("PRAGMA foreign_keys").fetchone()
        assert result[0] == 1


def test_audit_update_prohibited():
    connection = sqlite3.connect(":memory:")

    try:
        with operational_connection() as source:
            source.backup(connection)

        connection.execute(
            """
            INSERT INTO audit_events (
                event_id, timestamp, customer_id,
                event_type, status, details
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "test-audit",
                "2026-12-31",
                "mindbank",
                "TEST",
                "SUCCESS",
                "{}",
            ),
        )

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE audit_events SET status = 'MODIFIED'")
    finally:
        connection.close()

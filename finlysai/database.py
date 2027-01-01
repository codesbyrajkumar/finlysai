import sqlite3
from contextlib import contextmanager

import duckdb

from finlysai.config import (
    DUCKDB_PATH,
    SQLITE_PATH,
    get_settings,
    initialize_directories,
)


@contextmanager
def analytical_connection(read_only: bool = True):
    settings = get_settings()

    connection = duckdb.connect(
        str(DUCKDB_PATH),
        read_only=read_only,
        config={
            "memory_limit": settings.duckdb_memory_limit,
            "threads": settings.duckdb_threads,
            "enable_external_access": "false",
            "autoinstall_known_extensions": "false",
            "autoload_known_extensions": "false",
        },
    )

    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def operational_connection():
    connection = sqlite3.connect(
        SQLITE_PATH,
        timeout=10,
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")

    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_databases() -> None:
    initialize_directories()

    with analytical_connection(read_only=False) as connection:
        connection.execute("SELECT 1")

    with operational_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS workflows (
                thread_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                query TEXT NOT NULL,
                workflow_type TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS approvals (
                approval_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                thread_id TEXT NOT NULL,
                action_id TEXT NOT NULL UNIQUE,
                action_type TEXT NOT NULL,
                parameters TEXT NOT NULL,
                fingerprint TEXT NOT NULL,
                justification TEXT NOT NULL,
                evidence TEXT NOT NULL,
                severity TEXT NOT NULL,
                required_level TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN (
                        'PENDING', 'APPROVED', 'REJECTED',
                        'EXPIRED', 'EXECUTED', 'FAILED'
                    )
                ),
                requested_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                reviewer TEXT,
                decision_at TEXT,
                reviewer_notes TEXT,
                FOREIGN KEY (thread_id)
                    REFERENCES workflows(thread_id)
            );

            CREATE TABLE IF NOT EXISTS cases (
                case_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                action_id TEXT NOT NULL UNIQUE,
                investigation_type TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                severity TEXT NOT NULL,
                exposure_paise INTEGER NOT NULL,
                evidence TEXT NOT NULL,
                assigned_team TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                resolved_at TEXT
            );

            CREATE TABLE IF NOT EXISTS executions (
                action_id TEXT PRIMARY KEY,
                approval_id TEXT NOT NULL UNIQUE,
                customer_id TEXT NOT NULL,
                fingerprint TEXT NOT NULL,
                result TEXT NOT NULL,
                executed_at TEXT NOT NULL,
                FOREIGN KEY (approval_id)
                    REFERENCES approvals(approval_id)
            );

            CREATE TABLE IF NOT EXISTS audit_events (
                event_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                customer_id TEXT NOT NULL,
                session_id TEXT,
                thread_id TEXT,
                agent TEXT,
                tool TEXT,
                event_type TEXT NOT NULL,
                action_id TEXT,
                approval_id TEXT,
                status TEXT NOT NULL,
                details TEXT NOT NULL,
                provider TEXT,
                latency_ms REAL,
                error_category TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_audit_thread
            ON audit_events(thread_id);

            CREATE INDEX IF NOT EXISTS idx_approvals_status
            ON approvals(customer_id, status);

            CREATE INDEX IF NOT EXISTS idx_cases_status
            ON cases(customer_id, status);

            CREATE TRIGGER IF NOT EXISTS audit_no_update
            BEFORE UPDATE ON audit_events
            BEGIN
                SELECT RAISE(ABORT, 'Audit updates prohibited');
            END;

            CREATE TRIGGER IF NOT EXISTS audit_no_delete
            BEFORE DELETE ON audit_events
            BEGIN
                SELECT RAISE(ABORT, 'Audit deletion prohibited');
            END;
            """
        )


if __name__ == "__main__":
    initialize_databases()
    print("DuckDB initialized")
    print("SQLite initialized")

import json
from datetime import UTC, datetime
from uuid import uuid4

from finlysai.config import get_settings
from finlysai.database import operational_connection


def write_audit(
    event_type: str,
    status: str,
    details: dict,
    session_id: str | None = None,
    thread_id: str | None = None,
    agent: str | None = None,
    tool: str | None = None,
    provider: str | None = None,
    latency_ms: float | None = None,
    error_category: str | None = None,
    action_id: str | None = None,
    approval_id: str | None = None,
) -> str:
    event_id = str(uuid4())

    with operational_connection() as connection:
        connection.execute(
            """
            INSERT INTO audit_events (
                event_id,
                timestamp,
                customer_id,
                session_id,
                thread_id,
                agent,
                tool,
                event_type,
                action_id,
                approval_id,
                status,
                details,
                provider,
                latency_ms,
                error_category
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                datetime.now(UTC).isoformat(),
                get_settings().customer_id,
                session_id,
                thread_id,
                agent,
                tool,
                event_type,
                action_id,
                approval_id,
                status,
                json.dumps(details, default=str),
                provider,
                latency_ms,
                error_category,
            ),
        )

    return event_id

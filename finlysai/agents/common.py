import json

from finlysai.ai.budget import RequestBudget
from finlysai.config import get_settings
from finlysai.database import operational_connection
from finlysai.services.audit import write_audit


def get_budget(state: dict) -> RequestBudget:
    settings = get_settings()

    with operational_connection() as connection:
        row = connection.execute(
            """
            SELECT COUNT(*)
            FROM audit_events
            WHERE thread_id = ?
            AND customer_id = ?
            AND event_type = 'LLM_REQUEST'
            AND status = 'STARTED'
            """,
            (
                state["thread_id"],
                state["customer_id"],
            ),
        ).fetchone()

    limit = min(settings.max_llm_requests, 6)

    consumed = min(
        limit,
        max(state.get("attempts", 0), row[0]),
    )

    return RequestBudget(
        limit=limit,
        attempts=consumed,
    )


def serializable(value):
    return json.loads(json.dumps(value, default=str))


def summarize_report(report: dict) -> dict:
    return serializable(
        {
            key: value[:5] if key == "findings" else value
            for key, value in report.items()
        }
    )


def record_tool(state: dict, agent: str, tool: str):
    write_audit(
        event_type="TOOL_CALL",
        status="SUCCESS",
        details={},
        session_id=state["session_id"],
        thread_id=state["thread_id"],
        agent=agent,
        tool=tool,
    )

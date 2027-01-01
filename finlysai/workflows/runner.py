from datetime import UTC, datetime
from threading import Lock
from uuid import uuid4

from langgraph.types import Command

from finlysai.config import get_settings
from finlysai.database import operational_connection
from finlysai.services.approvals import (
    ApprovalError,
    decide_approval,
    get_approval_for_state,
)
from finlysai.workflows.checkpoint import open_graph

WORKFLOW_LOCK = Lock()


def register_workflow(state: dict):
    timestamp = datetime.now(UTC).isoformat()

    with operational_connection() as connection:
        connection.execute(
            """
            INSERT INTO workflows (
                thread_id, customer_id, session_id, query,
                workflow_type, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                state["thread_id"],
                state["customer_id"],
                state["session_id"],
                state["query"],
                state["mode"],
                "RUNNING",
                timestamp,
                timestamp,
            ),
        )


def graph_config(thread_id: str) -> dict:
    return {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 20,
    }


def save_status(state: dict):
    with operational_connection() as connection:
        connection.execute(
            """
            UPDATE workflows
            SET status = ?, workflow_type = ?, updated_at = ?
            WHERE thread_id = ?
            """,
            (
                state["status"],
                state["mode"],
                datetime.now(UTC).isoformat(),
                state["thread_id"],
            ),
        )


def attach_approval(state: dict) -> dict:
    result = dict(state)

    if state.get("proposed_action"):
        result["approval"] = get_approval_for_state(state)

    return result


def start_workflow(
    query: str,
    mode: str = "auto",
    session_id: str | None = None,
    action_type: str = "",
    entity_id: str = "",
) -> dict:
    if not query.strip() or len(query) > 2000:
        raise ValueError("Query must contain 1 to 2000 characters")

    state = {
        "thread_id": str(uuid4()),
        "session_id": session_id or str(uuid4()),
        "customer_id": get_settings().customer_id,
        "query": query.strip(),
        "mode": mode,
        "action_type": action_type,
        "entity_id": entity_id,
        "attempts": 0,
        "status": "RUNNING",
    }

    config = graph_config(state["thread_id"])

    with WORKFLOW_LOCK:
        register_workflow(state)

        with open_graph() as graph:
            graph.invoke(state, config)
            result = dict(graph.get_state(config).values)

        save_status(result)

        return attach_approval(result)


def resume_workflow(
    thread_id: str,
    session_id: str,
    approval_id: str,
    fingerprint: str,
    decision: str,
    reviewer_token: str,
    reviewer_notes: str = "",
) -> dict:
    config = graph_config(thread_id)

    with WORKFLOW_LOCK:
        with open_graph() as graph:
            snapshot = graph.get_state(config)
            state = dict(snapshot.values)

            if not state:
                raise ApprovalError("Workflow not found")

            if (
                state["session_id"] != session_id
                or state["customer_id"] != get_settings().customer_id
            ):
                raise ApprovalError("Workflow context mismatch")

            approval = decide_approval(
                state=state,
                approval_id=approval_id,
                fingerprint=fingerprint,
                decision=decision,
                reviewer_token=reviewer_token,
                notes=reviewer_notes,
            )

            if "approval" in snapshot.next:
                graph.invoke(
                    Command(
                        resume={
                            "approval_id": approval["approval_id"],
                        }
                    ),
                    config,
                )

            elif "execution" in snapshot.next:
                graph.invoke(None, config)

            result = dict(graph.get_state(config).values)

        save_status(result)

        return attach_approval(result)

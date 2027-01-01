from copy import deepcopy
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import SecretStr

from finlysai.config import get_settings
from finlysai.database import (
    initialize_databases,
    operational_connection,
)
from finlysai.services.actions import execute_approved_action
from finlysai.services.approvals import (
    ApprovalError,
    action_fingerprint,
    decide_approval,
    request_approval,
)
from finlysai.workflows.runner import register_workflow


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "finlysai.database.SQLITE_PATH",
        tmp_path / "operations.sqlite",
    )

    settings = get_settings().model_copy(
        update={"reviewer_token": SecretStr("test-reviewer-token")}
    )

    monkeypatch.setattr(
        "finlysai.services.approvals.get_settings",
        lambda: settings,
    )

    initialize_databases()

    result = {
        "thread_id": str(uuid4()),
        "session_id": str(uuid4()),
        "customer_id": "mindbank",
        "query": "Investigate missing settlement",
        "mode": "action",
        "action_type": "create_reconciliation_case",
        "entity_id": "TXN0000001",
        "proposed_action": {
            "action_id": str(uuid4()),
            "action_type": "create_reconciliation_case",
            "entity_id": "TXN0000001",
            "severity": "MEDIUM",
            "exposure_paise": 10000,
            "assigned_team": "Financial Operations",
            "evidence": {"flags": ["MISSING_SETTLEMENT"]},
            "requires_approval": True,
        },
    }

    register_workflow(result)

    return result


def decide(state, approval, decision="APPROVE", token=None):
    return decide_approval(
        state=state,
        approval_id=approval["approval_id"],
        fingerprint=approval["fingerprint"],
        decision=decision,
        reviewer_token=(token if token is not None else "test-reviewer-token"),
    )


def case_count():
    with operational_connection() as connection:
        return connection.execute("SELECT COUNT(*) FROM cases").fetchone()[0]


def test_approval_request(state):
    approval = request_approval(state)
    assert approval["status"] == "PENDING"
    assert approval["fingerprint"] == action_fingerprint(state)


def test_request_idempotency(state):
    first = request_approval(state)
    second = request_approval(state)

    assert first["approval_id"] == second["approval_id"]


def test_unauthorized_reviewer(state):
    approval = request_approval(state)

    with pytest.raises(ApprovalError):
        decide(state, approval, token="invalid")


def test_execution_before_approval(state):
    approval = request_approval(state)

    with pytest.raises(ApprovalError):
        execute_approved_action(state, approval["approval_id"])

    assert case_count() == 0


def test_rejection_prevents_execution(state):
    approval = request_approval(state)
    result = decide(state, approval, "REJECT")

    assert result["status"] == "REJECTED"

    with pytest.raises(ApprovalError):
        execute_approved_action(state, approval["approval_id"])

    assert case_count() == 0


def test_approved_execution(state):
    approval = request_approval(state)
    decide(state, approval)

    result = execute_approved_action(
        state,
        approval["approval_id"],
    )

    assert result["executed"] is True
    assert result["simulated"] is True
    assert case_count() == 1


def test_duplicate_execution_prevented(state):
    approval = request_approval(state)
    decide(state, approval)

    first = execute_approved_action(
        state,
        approval["approval_id"],
    )

    second = execute_approved_action(
        state,
        approval["approval_id"],
    )

    assert first["case_id"] == second["case_id"]
    assert second["idempotent_replay"] is True
    assert case_count() == 1


def test_action_tampering_blocked(state):
    approval = request_approval(state)
    decide(state, approval)

    modified = deepcopy(state)

    modified["proposed_action"]["exposure_paise"] = 99999999

    with pytest.raises(ApprovalError):
        execute_approved_action(
            modified,
            approval["approval_id"],
        )

    assert case_count() == 0


def test_session_mismatch(state):
    approval = request_approval(state)
    modified = deepcopy(state)
    modified["session_id"] = str(uuid4())

    with pytest.raises(ApprovalError):
        decide(modified, approval)


def test_expired_approval(state):
    approval = request_approval(state)

    expired_at = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()

    with operational_connection() as connection:
        connection.execute(
            """
            UPDATE approvals
            SET expires_at = ?
            WHERE approval_id = ?
            """,
            (expired_at, approval["approval_id"]),
        )

    result = decide(state, approval)

    assert result["status"] == "EXPIRED"
    assert case_count() == 0


def test_execution_after_expiration(state):
    approval = request_approval(state)
    decide(state, approval)

    expired_at = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()

    with operational_connection() as connection:
        connection.execute(
            """
            UPDATE approvals
            SET expires_at = ?
            WHERE approval_id = ?
            """,
            (expired_at, approval["approval_id"]),
        )

    result = execute_approved_action(
        state,
        approval["approval_id"],
    )

    assert result["status"] == "EXPIRED"
    assert result["executed"] is False


def test_unauthorized_action(state):
    state["proposed_action"]["action_type"] = "transfer_money"

    with pytest.raises(ApprovalError):
        request_approval(state)


def test_atomic_rollback(state):
    approval = request_approval(state)
    decide(state, approval)

    with operational_connection() as connection:
        connection.execute(
            """
            CREATE TRIGGER force_execution_failure
            BEFORE INSERT ON executions
            BEGIN
                SELECT RAISE(ABORT, 'Forced test failure');
            END
            """
        )

    import sqlite3

    with pytest.raises(sqlite3.IntegrityError):
        execute_approved_action(
            state,
            approval["approval_id"],
        )

    assert case_count() == 0

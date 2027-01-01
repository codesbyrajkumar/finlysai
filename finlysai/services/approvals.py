import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from finlysai.config import get_customer_config, get_settings
from finlysai.database import operational_connection


class ApprovalError(RuntimeError):
    pass


def utcnow():
    return datetime.now(UTC)


def canonical_json(value) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def action_fingerprint(state: dict) -> str:
    payload = {
        "customer_id": state["customer_id"],
        "session_id": state["session_id"],
        "thread_id": state["thread_id"],
        "proposal": state["proposed_action"],
    }

    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def validate_proposal(state: dict):
    config = get_customer_config()
    proposal = state["proposed_action"]

    if state["customer_id"] != get_settings().customer_id:
        raise ApprovalError("Invalid customer")

    if proposal["action_type"] not in config["approval"]["allowed_actions"]:
        raise ApprovalError("Unauthorized action")

    if proposal["action_type"] != state["action_type"]:
        raise ApprovalError("Action type mismatch")

    if proposal["entity_id"] != state["entity_id"]:
        raise ApprovalError("Entity mismatch")

    if proposal.get("requires_approval") is not True:
        raise ApprovalError("Approval is mandatory")

    if type(proposal["exposure_paise"]) is not int:
        raise ApprovalError("Exposure must be integer paise")

    if proposal["exposure_paise"] < 0:
        raise ApprovalError("Invalid exposure")

    if proposal["severity"] not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
        raise ApprovalError("Invalid severity")

    teams = {
        "create_fraud_investigation": "fraud",
        "create_reconciliation_case": "reconciliation",
        "create_credit_risk_review": "credit",
    }

    expected_team = config["approval"]["teams"][teams[proposal["action_type"]]]

    if proposal["assigned_team"] != expected_team:
        raise ApprovalError("Invalid assigned team")

    if not proposal.get("evidence"):
        raise ApprovalError("Supporting evidence required")


def append_event(
    connection,
    approval: dict,
    event_type: str,
    status: str,
    details: dict,
):
    connection.execute(
        """
        INSERT INTO audit_events (
            event_id, timestamp, customer_id, session_id,
            thread_id, agent, event_type, action_id,
            approval_id, status, details
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(uuid4()),
            utcnow().isoformat(),
            approval["customer_id"],
            approval["session_id"],
            approval["thread_id"],
            "execution",
            event_type,
            approval["action_id"],
            approval["approval_id"],
            status,
            canonical_json(details),
        ),
    )


def verify_binding(approval: dict, state: dict):
    expected = action_fingerprint(state)

    same_context = all(
        approval[key] == state[key]
        for key in ("customer_id", "session_id", "thread_id")
    )

    if not same_context:
        raise ApprovalError("Approval context mismatch")

    if not hmac.compare_digest(approval["fingerprint"], expected):
        raise ApprovalError("Action fingerprint mismatch")

    if approval["parameters"] != canonical_json(state["proposed_action"]):
        raise ApprovalError("Stored action parameters mismatch")

    if approval["action_id"] != state["proposed_action"]["action_id"]:
        raise ApprovalError("Action ID mismatch")


def request_approval(state: dict) -> dict:
    validate_proposal(state)

    config = get_customer_config()["approval"]
    proposal = state["proposed_action"]
    fingerprint = action_fingerprint(state)
    now = utcnow()

    expires = now + timedelta(minutes=config["expiration_minutes"])

    with operational_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        workflow = connection.execute(
            """
            SELECT customer_id, session_id
            FROM workflows
            WHERE thread_id = ?
            """,
            (state["thread_id"],),
        ).fetchone()

        if not workflow or (
            workflow["customer_id"] != state["customer_id"]
            or workflow["session_id"] != state["session_id"]
        ):
            raise ApprovalError("Workflow context not found")

        existing = connection.execute(
            """
            SELECT * FROM approvals
            WHERE action_id = ?
            """,
            (proposal["action_id"],),
        ).fetchone()

        if existing:
            result = dict(existing)
            verify_binding(result, state)
            return result

        approval_id = str(uuid4())

        connection.execute(
            """
            INSERT INTO approvals (
                approval_id, customer_id, session_id,
                thread_id, action_id, action_type,
                parameters, fingerprint, justification,
                evidence, severity, required_level,
                status, requested_at, expires_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                approval_id,
                state["customer_id"],
                state["session_id"],
                state["thread_id"],
                proposal["action_id"],
                proposal["action_type"],
                canonical_json(proposal),
                fingerprint,
                "Evidence-backed simulated case creation",
                canonical_json(proposal["evidence"]),
                proposal["severity"],
                config["reviewer"],
                "PENDING",
                now.isoformat(),
                expires.isoformat(),
            ),
        )

        result = dict(
            connection.execute(
                "SELECT * FROM approvals WHERE approval_id = ?",
                (approval_id,),
            ).fetchone()
        )

        append_event(
            connection,
            result,
            "APPROVAL_REQUESTED",
            "PENDING",
            {"fingerprint": fingerprint},
        )

        return result


def get_approval_for_state(state: dict) -> dict:
    proposal = state["proposed_action"]

    with operational_connection() as connection:
        row = connection.execute(
            """
            SELECT * FROM approvals
            WHERE action_id = ?
            """,
            (proposal["action_id"],),
        ).fetchone()

    if not row:
        raise ApprovalError("Approval not found")

    approval = dict(row)
    verify_binding(approval, state)

    return approval


def authorize_reviewer(token: str):
    expected = get_settings().reviewer_token.get_secret_value()

    if not expected or not hmac.compare_digest(expected, token):
        raise ApprovalError("Reviewer authorization failed")


def decide_approval(
    state: dict,
    approval_id: str,
    fingerprint: str,
    decision: str,
    reviewer_token: str,
    notes: str = "",
) -> dict:
    authorize_reviewer(reviewer_token)

    if decision not in {"APPROVE", "REJECT"}:
        raise ApprovalError("Invalid approval decision")

    if len(notes) > 2000:
        raise ApprovalError("Reviewer notes exceed limit")

    with operational_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute(
            "SELECT * FROM approvals WHERE approval_id = ?",
            (approval_id,),
        ).fetchone()

        if not row:
            raise ApprovalError("Approval not found")

        approval = dict(row)

        verify_binding(approval, state)

        if not hmac.compare_digest(approval["fingerprint"], fingerprint):
            raise ApprovalError("Submitted fingerprint mismatch")

        status = approval["status"]
        reviewer = get_customer_config()["approval"]["reviewer"]

        if status == "EXECUTED" and decision == "APPROVE":
            return approval

        requested_status = "APPROVED" if decision == "APPROVE" else "REJECTED"

        if status == "EXPIRED":
            return approval

        if status not in {"PENDING", requested_status}:
            raise ApprovalError("Approval already decided")

        now = utcnow()

        if status in {"PENDING", "APPROVED"} and now >= datetime.fromisoformat(
            approval["expires_at"]
        ):
            connection.execute(
                """
                UPDATE approvals
                SET status = 'EXPIRED'
                WHERE approval_id = ?
                """,
                (approval_id,),
            )

            append_event(
                connection,
                approval,
                "APPROVAL_EXPIRED",
                "EXPIRED",
                {},
            )

        elif status == "PENDING":
            connection.execute(
                """
                UPDATE approvals
                SET status = ?, reviewer = ?,
                    decision_at = ?, reviewer_notes = ?
                WHERE approval_id = ?
                """,
                (
                    requested_status,
                    reviewer,
                    now.isoformat(),
                    notes,
                    approval_id,
                ),
            )

            append_event(
                connection,
                approval,
                "APPROVAL_DECIDED",
                requested_status,
                {"reviewer": reviewer},
            )

        return dict(
            connection.execute(
                "SELECT * FROM approvals WHERE approval_id = ?",
                (approval_id,),
            ).fetchone()
        )

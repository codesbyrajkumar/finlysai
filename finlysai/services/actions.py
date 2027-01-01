import json
from datetime import datetime
from uuid import uuid4

from finlysai.database import operational_connection
from finlysai.services.approvals import (
    ApprovalError,
    append_event,
    canonical_json,
    utcnow,
    validate_proposal,
    verify_binding,
)


def execute_approved_action(
    state: dict,
    approval_id: str,
) -> dict:
    validate_proposal(state)
    proposal = state["proposed_action"]

    types = {
        "create_fraud_investigation": "FRAUD",
        "create_reconciliation_case": "RECONCILIATION",
        "create_credit_risk_review": "CREDIT",
    }

    with operational_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute(
            "SELECT * FROM approvals WHERE approval_id = ?",
            (approval_id,),
        ).fetchone()

        if not row:
            raise ApprovalError("Approval does not exist")

        approval = dict(row)
        verify_binding(approval, state)

        existing = connection.execute(
            """
            SELECT *
            FROM executions
            WHERE action_id = ?
            """,
            (proposal["action_id"],),
        ).fetchone()

        if existing:
            if (
                existing["fingerprint"] != approval["fingerprint"]
                or existing["approval_id"] != approval_id
                or approval["status"] != "EXECUTED"
            ):
                raise ApprovalError("Execution record mismatch")

            result = json.loads(existing["result"])
            result["idempotent_replay"] = True

            return result

        if approval["status"] != "APPROVED":
            raise ApprovalError("Action not approved")

        now = utcnow()

        if now >= datetime.fromisoformat(approval["expires_at"]):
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

            return {
                "executed": False,
                "status": "EXPIRED",
            }

        case_id = f"CASE-{uuid4().hex[:12].upper()}"
        investigation_type = types[proposal["action_type"]]

        connection.execute(
            """
            INSERT INTO cases (
                case_id, customer_id, action_id,
                investigation_type, entity_id,
                title, description, severity,
                exposure_paise, evidence,
                assigned_team, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                case_id,
                state["customer_id"],
                proposal["action_id"],
                investigation_type,
                proposal["entity_id"],
                f"{investigation_type} review: {proposal['entity_id']}",
                "Simulated case created from approved evidence.",
                proposal["severity"],
                proposal["exposure_paise"],
                canonical_json(proposal["evidence"]),
                proposal["assigned_team"],
                "OPEN",
                now.isoformat(),
            ),
        )

        result = {
            "executed": True,
            "status": "EXECUTED",
            "case_id": case_id,
            "action_id": proposal["action_id"],
            "investigation_type": investigation_type,
            "entity_id": proposal["entity_id"],
            "assigned_team": proposal["assigned_team"],
            "simulated": True,
            "idempotent_replay": False,
        }

        connection.execute(
            """
            INSERT INTO executions (
                action_id, approval_id, customer_id,
                fingerprint, result, executed_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                proposal["action_id"],
                approval_id,
                state["customer_id"],
                approval["fingerprint"],
                canonical_json(result),
                now.isoformat(),
            ),
        )

        connection.execute(
            """
            UPDATE approvals
            SET status = 'EXECUTED'
            WHERE approval_id = ?
            """,
            (approval_id,),
        )

        append_event(
            connection,
            approval,
            "ACTION_EXECUTED",
            "SUCCESS",
            {"case_id": case_id},
        )

        return result

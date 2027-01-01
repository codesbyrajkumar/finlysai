from finlysai.services.actions import execute_approved_action
from finlysai.services.approvals import (
    ApprovalError,
    get_approval_for_state,
)


def execution_agent(state: dict) -> dict:
    try:
        approval = get_approval_for_state(state)

        result = execute_approved_action(
            state,
            approval["approval_id"],
        )

    except ApprovalError as exc:
        return {
            "status": "EXECUTION_BLOCKED",
            "execution": {
                "executed": False,
                "reason": str(exc),
            },
        }

    return {
        "status": result["status"],
        "execution": result,
    }

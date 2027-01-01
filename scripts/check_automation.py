import json

from finlysai.config import get_settings
from finlysai.workflows.runner import (
    resume_workflow,
    start_workflow,
)


def main():
    result = start_workflow(
        query="Investigate the missing settlement TXN0000001",
        mode="action",
        action_type="create_reconciliation_case",
        entity_id="TXN0000001",
    )

    approval = result["approval"]

    print("WORKFLOW STATUS:", result["status"])
    print("APPROVAL ID:", approval["approval_id"])
    print("FINGERPRINT:", approval["fingerprint"])
    print("APPROVAL STATUS:", approval["status"])
    print("EXPIRES AT:", approval["expires_at"])

    print("\nPROPOSED ACTION:")
    print(
        json.dumps(
            result["proposed_action"],
            indent=2,
        )
    )

    choice = input("\nType APPROVE or REJECT for this simulated case: ").strip().upper()

    if choice not in {"APPROVE", "REJECT"}:
        print("No decision recorded")
        return

    updated = resume_workflow(
        thread_id=result["thread_id"],
        session_id=result["session_id"],
        approval_id=approval["approval_id"],
        fingerprint=approval["fingerprint"],
        decision=choice,
        reviewer_token=get_settings().reviewer_token.get_secret_value(),
        reviewer_notes="Local demonstration",
    )

    print("\nFINAL STATUS:", updated["status"])

    print(
        json.dumps(
            updated.get("execution", {}),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

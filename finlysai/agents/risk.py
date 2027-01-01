from finlysai.agents.common import (
    record_tool,
    serializable,
    summarize_report,
)
from finlysai.engines.credit import credit_report
from finlysai.engines.fraud import fraud_report, score_transactions
from finlysai.engines.operational import operational_report


def risk_agent(state: dict) -> dict:
    query = state["query"].lower()
    action = state.get("action_type", "")
    entity_id = state.get("entity_id")

    if action == "create_fraud_investigation":
        target = next(
            (
                row
                for row in score_transactions()
                if row["transaction_id"] == entity_id
                and row["severity"] in {"HIGH", "CRITICAL"}
            ),
            None,
        )

        result = {"target": target}
        tool = "fraud_investigation"

    elif action == "create_credit_risk_review" or any(
        word in query for word in ("credit", "loan", "overdue")
    ):
        report = credit_report()
        result = summarize_report(report)
        tool = "credit_risk"

        if entity_id:
            result["target"] = next(
                (row for row in report["findings"] if row["loan_id"] == entity_id),
                None,
            )

    elif any(word in query for word in ("gateway", "latency", "operational")):
        result = operational_report()
        tool = "operational_risk"

    else:
        result = summarize_report(fraud_report())
        tool = "fraud_risk"

    record_tool(state, "risk", tool)

    return {"data": serializable(result)}

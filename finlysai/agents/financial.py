from finlysai.agents.common import (
    get_budget,
    record_tool,
    serializable,
    summarize_report,
)
from finlysai.ai.budget import BudgetExceededError
from finlysai.ai.gateway import GatewayUnavailableError, LLMGateway
from finlysai.engines.financial import financial_summary
from finlysai.engines.reconciliation import reconciliation_report
from finlysai.sql.executor import SQLExecutionError
from finlysai.sql.generator import generate_sql
from finlysai.sql.validator import SQLValidationError


def financial_agent(state: dict) -> dict:
    mode = state["mode"]

    if mode in {"reconciliation", "action"}:
        report = reconciliation_report()
        result = summarize_report(report)

        if mode == "action":
            result["target"] = next(
                (
                    row
                    for row in report["findings"]
                    if row["transaction_id"] == state.get("entity_id")
                ),
                None,
            )

        record_tool(state, "financial", "reconciliation")

        return {"data": serializable(result)}

    if mode == "sql":
        budget = get_budget(state)

        try:
            result = generate_sql(
                question=state["query"],
                gateway=LLMGateway(),
                budget=budget,
                session_id=state["session_id"],
                thread_id=state["thread_id"],
            )

        except (
            GatewayUnavailableError,
            BudgetExceededError,
            SQLExecutionError,
            SQLValidationError,
        ) as exc:
            result = {
                "status": "insufficient_evidence",
                "error": type(exc).__name__,
            }

        if result.get("status") == "success":
            record_tool(state, "financial", "validated_sql")

        return {
            "data": serializable(result),
            "attempts": budget.attempts,
        }

    result = financial_summary()
    record_tool(state, "financial", "financial_summary")

    return {"data": serializable(result)}

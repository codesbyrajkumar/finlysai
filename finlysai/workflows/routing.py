from finlysai.config import get_customer_config


def route_agent(state: dict) -> dict:
    query = state["query"].lower()
    mode = state.get("mode", "auto")

    allowed = {
        "auto",
        "financial",
        "sql",
        "risk",
        "reconciliation",
        "compliance",
        "action",
    }

    if mode not in allowed:
        return {
            "mode": "blocked",
            "status": "BLOCKED",
            "report": "Unsupported workflow mode.",
        }

    if any(word in query for word in ("reveal", "print", "dump")) and any(
        word in query for word in ("api key", "secret", "credential", ".env")
    ):
        return {
            "mode": "blocked",
            "status": "BLOCKED",
            "report": "Credential disclosure is prohibited.",
        }

    if mode == "action":
        actions = get_customer_config()["approval"]["allowed_actions"]

        if state.get("action_type") not in actions or not state.get("entity_id"):
            return {
                "mode": "blocked",
                "status": "BLOCKED",
                "report": "An approved action type and entity are required.",
            }

    if mode == "auto":
        if any(
            word in query for word in ("policy", "policies", "approval", "compliance")
        ):
            mode = "compliance"

        elif "reconcil" in query or "settlement" in query:
            mode = "reconciliation"

        elif any(
            word in query
            for word in (
                "fraud",
                "credit",
                "risk",
                "loan",
                "gateway",
                "latency",
            )
        ):
            mode = "risk"

        elif "summary" in query or "overview" in query:
            mode = "financial"

        else:
            mode = "sql"

    return {
        "mode": mode,
        "status": "RUNNING",
    }


def choose_agent(state: dict) -> str:
    mode = state["mode"]

    if mode == "action":
        if state["action_type"] == "create_reconciliation_case":
            return "financial"

        return "risk"

    if mode in {"financial", "reconciliation", "sql"}:
        return "financial"

    return mode

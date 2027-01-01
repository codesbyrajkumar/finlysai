from finlysai.agents.common import record_tool
from finlysai.rag.retrieval import retrieve_policies


def compliance_agent(state: dict) -> dict:
    query = state["query"]

    if state["mode"] == "action":
        query = "MindBank human approval policy and case management requirements"

    policies = retrieve_policies(query)
    record_tool(state, "compliance", "policy_retrieval")

    return {"policies": policies}

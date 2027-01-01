from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from finlysai.agents.compliance import compliance_agent
from finlysai.agents.execution import execution_agent
from finlysai.agents.financial import financial_agent
from finlysai.agents.investigation import investigation_agent
from finlysai.agents.risk import risk_agent
from finlysai.services.approvals import get_approval_for_state, request_approval
from finlysai.workflows.routing import choose_agent, route_agent
from finlysai.workflows.state import WorkflowState


def approval_node(state: dict) -> dict:
    approval = request_approval(state)

    interrupt(
        {
            "type": "HUMAN_APPROVAL_REQUIRED",
            "approval_id": approval["approval_id"],
            "fingerprint": approval["fingerprint"],
            "expires_at": approval["expires_at"],
            "proposed_action": state["proposed_action"],
        }
    )

    approval = get_approval_for_state(state)

    if approval["status"] in {"APPROVED", "EXECUTED"}:
        return {"decision": "APPROVE"}

    if approval["status"] == "REJECTED":
        return {
            "decision": "REJECT",
            "status": "REJECTED",
        }

    if approval["status"] == "EXPIRED":
        return {
            "decision": "REJECT",
            "status": "EXPIRED",
        }

    return {
        "decision": "REJECT",
        "status": "APPROVAL_NOT_AUTHORIZED",
    }


def after_investigation(state: dict) -> str:
    return "approval" if state.get("proposed_action") else "end"


def after_approval(state: dict) -> str:
    return "execution" if state.get("decision") == "APPROVE" else "end"


def build_graph(checkpointer=None):
    graph = StateGraph(WorkflowState)

    graph.add_node("router", route_agent)
    graph.add_node("financial", financial_agent)
    graph.add_node("risk", risk_agent)
    graph.add_node("compliance", compliance_agent)
    graph.add_node("investigation", investigation_agent)
    graph.add_node("approval", approval_node)
    graph.add_node("execution", execution_agent)

    graph.add_edge(START, "router")

    graph.add_conditional_edges(
        "router",
        choose_agent,
        {
            "financial": "financial",
            "risk": "risk",
            "compliance": "compliance",
            "blocked": END,
        },
    )

    graph.add_edge("financial", "compliance")
    graph.add_edge("risk", "compliance")
    graph.add_edge("compliance", "investigation")

    graph.add_conditional_edges(
        "investigation",
        after_investigation,
        {
            "approval": "approval",
            "end": END,
        },
    )

    graph.add_conditional_edges(
        "approval",
        after_approval,
        {
            "execution": "execution",
            "end": END,
        },
    )

    graph.add_edge("execution", END)

    return graph.compile(checkpointer=checkpointer)

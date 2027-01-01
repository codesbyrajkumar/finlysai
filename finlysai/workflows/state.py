from typing import TypedDict


class WorkflowState(TypedDict, total=False):
    thread_id: str
    session_id: str
    customer_id: str
    query: str
    mode: str
    action_type: str
    entity_id: str
    status: str
    attempts: int
    data: dict
    policies: list[dict]
    proposed_action: dict
    decision: str
    report: str
    provider: str
    model: str
    execution: dict

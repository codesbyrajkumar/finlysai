from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class WorkflowRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=2000)

    mode: Literal[
        "auto",
        "financial",
        "sql",
        "risk",
        "reconciliation",
        "compliance",
        "action",
    ] = "auto"

    session_id: str | None = Field(
        default=None,
        max_length=100,
    )

    action_type: str = Field(default="", max_length=100)
    entity_id: str = Field(default="", max_length=100)


class ApprovalDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thread_id: str
    session_id: str

    fingerprint: str = Field(
        min_length=64,
        max_length=64,
    )

    decision: Literal["APPROVE", "REJECT"]

    reviewer_notes: str = Field(
        default="",
        max_length=2000,
    )


class PolicySearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=5)

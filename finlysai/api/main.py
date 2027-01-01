from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Query

from finlysai.api.schemas import (
    ApprovalDecision,
    PolicySearchRequest,
    WorkflowRequest,
)
from finlysai.config import get_settings
from finlysai.database import initialize_databases
from finlysai.engines.credit import credit_report
from finlysai.engines.financial import (
    daily_transaction_summary,
    financial_summary,
    gateway_summary,
    payment_method_summary,
)
from finlysai.engines.fraud import fraud_report
from finlysai.engines.operational import operational_report
from finlysai.engines.reconciliation import reconciliation_report
from finlysai.rag.retrieval import retrieve_policies
from finlysai.services.approvals import ApprovalError
from finlysai.services.records import list_records, operational_counts
from finlysai.workflows.runner import resume_workflow, start_workflow


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_databases()
    yield


app = FastAPI(
    title="FinlysAI API",
    description="MindBank synthetic financial intelligence platform",
    version="0.1.0",
    lifespan=lifespan,
)


def summary_only(report: dict) -> dict:
    return {key: value for key, value in report.items() if key != "findings"}


@app.get("/")
def root():
    return {
        "application": "FinlysAI",
        "customer": "MindBank",
        "version": "0.1.0",
        "synthetic_data": True,
    }


@app.get("/health")
def health():
    settings = get_settings()

    return {
        "status": "healthy",
        "customer_id": settings.customer_id,
        "configured_providers": {
            "gemini": bool(
                settings.gemini_api_key.get_secret_value() and settings.gemini_model
            ),
            "groq": bool(
                settings.groq_api_key.get_secret_value() and settings.groq_model
            ),
            "openrouter": bool(
                settings.openrouter_api_key.get_secret_value()
                and settings.openrouter_model
            ),
        },
    }


@app.get("/api/overview")
def overview():
    return {
        "financial": financial_summary(),
        "reconciliation": summary_only(reconciliation_report()),
        "fraud": summary_only(fraud_report()),
        "credit": summary_only(credit_report()),
        "operations": operational_counts(),
    }


@app.get("/api/financial")
def financial():
    return financial_summary()


@app.get("/api/financial/gateways")
def financial_gateways():
    return gateway_summary()


@app.get("/api/financial/daily")
def financial_daily():
    return daily_transaction_summary()


@app.get("/api/financial/payment-methods")
def financial_payment_methods():
    return payment_method_summary()


@app.get("/api/reconciliation")
def reconciliation():
    return reconciliation_report()


@app.get("/api/risk/fraud")
def fraud():
    return fraud_report()


@app.get("/api/risk/credit")
def credit():
    return credit_report()


@app.get("/api/risk/operational")
def operational():
    return operational_report()


@app.post("/api/policies/search")
def policy_search(request: PolicySearchRequest):
    return {
        "results": retrieve_policies(
            request.query,
            request.top_k,
        )
    }


@app.post("/api/workflows")
def create_workflow(request: WorkflowRequest):
    try:
        return start_workflow(**request.model_dump())

    except (ValueError, ApprovalError) as exc:
        raise HTTPException(
            status_code=400,
            detail="Workflow request rejected",
        ) from exc


@app.get("/api/workflows")
def workflows(
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    return list_records("workflows", limit)


@app.get("/api/approvals")
def approvals(
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    status: str | None = None,
):
    return list_records("approvals", limit, status)


@app.post("/api/approvals/{approval_id}/decision")
def approval_decision(
    approval_id: str,
    request: ApprovalDecision,
    reviewer_token: Annotated[
        str | None,
        Header(alias="X-Reviewer-Token"),
    ] = None,
):
    if not reviewer_token:
        raise HTTPException(
            status_code=401,
            detail="Reviewer authorization required",
        )

    try:
        return resume_workflow(
            approval_id=approval_id,
            reviewer_token=reviewer_token,
            **request.model_dump(),
        )

    except ApprovalError as exc:
        raise HTTPException(
            status_code=403,
            detail="Approval decision rejected",
        ) from exc


@app.get("/api/cases")
def cases(
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    return list_records("cases", limit)


@app.get("/api/executions")
def executions(
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    return list_records("executions", limit)


@app.get("/api/audit")
def audit(
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    status: str | None = None,
):
    return list_records("audit_events", limit, status)

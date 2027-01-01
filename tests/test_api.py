import pytest
from fastapi.testclient import TestClient

from finlysai.api.main import app


@pytest.fixture
def client():
    with TestClient(app) as connection:
        yield connection


def test_root(client):
    result = client.get("/")

    assert result.status_code == 200
    assert result.json()["application"] == "FinlysAI"


def test_health(client):
    result = client.get("/health")

    assert result.status_code == 200
    assert result.json()["status"] == "healthy"


def test_overview(client):
    result = client.get("/api/overview")

    assert result.status_code == 200
    assert result.json()["financial"]["total_transactions"] == 10000


def test_financial(client):
    result = client.get("/api/financial")

    assert result.status_code == 200
    assert result.json()["successful_transactions"] == 9334


def test_reconciliation(client):
    result = client.get("/api/reconciliation")

    assert result.status_code == 200
    assert result.json()["exception_transactions"] == 160


def test_fraud(client):
    result = client.get("/api/risk/fraud")

    assert result.status_code == 200
    assert result.json()["transactions_scored"] == 10000


def test_credit(client):
    result = client.get("/api/risk/credit")

    assert result.status_code == 200
    assert result.json()["total_loans"] == 500


def test_operational(client):
    result = client.get("/api/risk/operational")

    assert result.status_code == 200
    assert result.json()["settlement_backlog"] == 40


@pytest.mark.parametrize(
    "path",
    [
        "/api/workflows",
        "/api/approvals",
        "/api/cases",
        "/api/executions",
        "/api/audit",
    ],
)
def test_record_routes(client, path):
    result = client.get(path)

    assert result.status_code == 200
    assert isinstance(result.json(), list)


def test_record_limit(client):
    result = client.get("/api/audit", params={"limit": 500})
    assert result.status_code == 422


def test_policy_search(client):
    result = client.post(
        "/api/policies/search",
        json={
            "query": "MindBank human approval policy",
            "top_k": 3,
        },
    )

    assert result.status_code == 200

    sources = {row["source"] for row in result.json()["results"]}

    assert "08_human_approval.txt" in sources


def test_workflow_submission(client, monkeypatch):
    monkeypatch.setattr(
        "finlysai.api.main.start_workflow",
        lambda **kwargs: {
            "status": "COMPLETED",
            "report": "Mock financial result",
        },
    )

    result = client.post(
        "/api/workflows",
        json={
            "query": "Financial summary",
            "mode": "financial",
        },
    )

    assert result.status_code == 200
    assert result.json()["status"] == "COMPLETED"


def test_invalid_workflow_mode(client):
    result = client.post(
        "/api/workflows",
        json={
            "query": "Test",
            "mode": "unsupported",
        },
    )

    assert result.status_code == 422


def test_approval_requires_token(client):
    result = client.post(
        "/api/approvals/test/decision",
        json={
            "thread_id": "test-thread",
            "session_id": "test-session",
            "fingerprint": "a" * 64,
            "decision": "APPROVE",
        },
    )

    assert result.status_code == 401


def test_approval_request_validation(client):
    result = client.post(
        "/api/approvals/test/decision",
        json={
            "thread_id": "test-thread",
            "session_id": "test-session",
            "fingerprint": "invalid",
            "decision": "APPROVE",
        },
    )

    assert result.status_code == 422

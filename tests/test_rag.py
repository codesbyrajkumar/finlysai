import numpy as np
import pytest

from finlysai.rag.embeddings import get_embeddings
from finlysai.rag.ingestion import (
    get_collection,
    ingest_policies,
)
from finlysai.rag.retrieval import retrieve_policies


@pytest.fixture(scope="module", autouse=True)
def index_policies():
    return ingest_policies()


def test_embedding_dimension():
    result = get_embeddings().embed_query("Financial operations")

    assert len(result) == 384


def test_embedding_normalization():
    result = get_embeddings().embed_query("Financial risk management")

    assert np.isclose(
        np.linalg.norm(result),
        1.0,
        atol=1e-5,
    )


def test_batch_embeddings():
    result = get_embeddings().embed_documents(["Credit risk", "Transaction monitoring"])

    assert np.asarray(result).shape == (2, 384)


def test_document_count():
    assert get_collection().count() == 15


def test_idempotent_ingestion():
    ingest_policies()
    assert get_collection().count() == 15


def test_retrieval_limit():
    assert len(retrieve_policies("Risk", top_k=100)) <= 5


def test_empty_query():
    assert retrieve_policies("") == []


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        (
            "Human approval policy and approval expiration",
            "08_human_approval.txt",
        ),
        (
            "Settlement reconciliation deadline",
            "02_settlement_reconciliation.txt",
        ),
        (
            "Loan credit risk and overdue days",
            "04_credit_risk.txt",
        ),
        (
            "Read-only SQL data access policy",
            "10_data_access.txt",
        ),
    ],
)
def test_policy_retrieval(query, expected):
    results = retrieve_policies(query)

    assert expected in {result["source"] for result in results}


def test_citation_metadata():
    results = retrieve_policies("Human approval policy")

    assert results

    for result in results:
        assert result["citation"].startswith("S")
        assert result["source"].endswith(".txt")
        assert result["text"]

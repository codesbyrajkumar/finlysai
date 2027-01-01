import pandas as pd
import pytest

from finlysai.config import DATA_DIR
from finlysai.engines.credit import credit_report
from finlysai.engines.financial import (
    daily_transaction_summary,
    financial_summary,
    gateway_summary,
    payment_method_summary,
)
from finlysai.engines.fraud import (
    fraud_report,
    score_transactions,
)
from finlysai.engines.operational import operational_report
from finlysai.engines.reconciliation import reconciliation_report


@pytest.fixture(scope="module")
def financial():
    return financial_summary()


@pytest.fixture(scope="module")
def reconciliation():
    return reconciliation_report()


@pytest.fixture(scope="module")
def fraud_scores():
    return score_transactions()


@pytest.fixture(scope="module")
def credit():
    return credit_report()


def test_total_transactions(financial):
    assert financial["total_transactions"] == 10000


def test_transaction_status_totals(financial):
    assert (
        financial["successful_transactions"]
        + financial["failed_transactions"]
        + financial["pending_transactions"]
        == financial["total_transactions"]
    )


def test_financial_volume(financial):
    assert financial["successful_volume_paise"] > 0
    assert financial["total_fees_paise"] > 0


def test_transaction_success_rate(financial):
    assert 0 <= financial["success_rate"] <= 1


def test_gateway_summary():
    records = gateway_summary()
    assert len(records) == 3
    assert sum(row["transactions"] for row in records) == 10000


def test_payment_methods():
    records = payment_method_summary()
    assert len(records) == 4
    assert sum(row["transactions"] for row in records) == 10000


def test_daily_summary():
    records = daily_transaction_summary()
    assert sum(row["transactions"] for row in records) == 10000


def test_reconciliation_total(reconciliation):
    assert reconciliation["transactions_checked"] == 5000


def test_reconciled_transactions(reconciliation):
    assert reconciliation["reconciled_transactions"] == 4840


def test_exception_counts(reconciliation):
    assert reconciliation["exception_transactions"] == 160
    assert reconciliation["missing_settlements"] == 40
    assert reconciliation["duplicate_settlements"] == 40
    assert reconciliation["amount_mismatches"] == 40
    assert reconciliation["delayed_settlements"] == 40


def test_reconciliation_ground_truth(reconciliation):
    expected = pd.read_csv(DATA_DIR / "ground_truth" / "reconciliation.csv")

    expected_pairs = set(
        zip(
            expected["transaction_id"],
            expected["scenario"],
            strict=True,
        )
    )

    detected = {
        (row["transaction_id"], flag)
        for row in reconciliation["findings"]
        for flag in row["flags"]
    }

    assert detected == expected_pairs


def test_fraud_score_count(fraud_scores):
    assert len(fraud_scores) == 10000


def test_fraud_score_bounds(fraud_scores):
    assert all(0 <= row["risk_score"] <= 100 for row in fraud_scores)


def test_fraud_explainability(fraud_scores):
    assert all(row["reasons"] for row in fraud_scores if row["risk_score"] > 0)


def test_duplicate_payment_detection(fraud_scores):
    detected = [row for row in fraud_scores if "duplicate_payment" in row["reasons"]]

    assert len(detected) == 60


def test_synthetic_fraud_detection(fraud_scores):
    truth = pd.read_csv(DATA_DIR / "ground_truth" / "fraud.csv")

    expected = set(truth["transaction_id"])

    detected = {
        row["transaction_id"]
        for row in fraud_scores
        if row["severity"] in {"HIGH", "CRITICAL"}
    }

    recall = len(expected & detected) / len(expected)
    assert recall >= 0.5


def test_fraud_report():
    report = fraud_report()

    assert report["transactions_scored"] == 10000

    assert (
        report["flagged_transactions"] == report["high_risk"] + report["critical_risk"]
    )


def test_credit_portfolio(credit):
    assert credit["total_loans"] == 500
    assert credit["portfolio_outstanding_paise"] > 0
    assert credit["overdue_amount_paise"] > 0


def test_credit_buckets(credit):
    assert sum(credit["delinquency_buckets"].values()) == 500


def test_credit_ground_truth(credit):
    truth = pd.read_csv(DATA_DIR / "ground_truth" / "credit.csv")

    expected = set(truth.loc[truth["high_risk"] == 1, "loan_id"])

    detected = {row["loan_id"] for row in credit["findings"]}

    assert detected == expected


def test_credit_exposure(credit):
    assert (
        0 <= credit["high_risk_exposure_paise"] <= credit["portfolio_outstanding_paise"]
    )


def test_operational_gateway_counts():
    report = operational_report()
    assert len(report["gateways"]) == 3


def test_operational_latency_detection():
    report = operational_report()
    assert report["high_latency_transactions"] == 300


def test_settlement_backlog():
    report = operational_report()
    assert report["settlement_backlog"] == 40

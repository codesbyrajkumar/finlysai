import pandas as pd
import pytest

from finlysai.config import DATA_DIR
from finlysai.database import analytical_connection


@pytest.fixture
def db():
    with analytical_connection() as connection:
        yield connection


@pytest.mark.parametrize(
    ("table", "expected"),
    [
        ("customers", 1000),
        ("accounts", 2000),
        ("transactions", 10000),
        ("settlements", 5000),
        ("loans", 500),
        ("repayments", 2000),
        ("risk_events", 300),
        ("historical_investigations", 100),
    ],
)
def test_table_counts(db, table, expected):
    actual = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    assert actual == expected


def test_unique_transactions(db):
    count, unique = db.execute(
        """
        SELECT COUNT(*), COUNT(DISTINCT transaction_id)
        FROM transactions
        """
    ).fetchone()

    assert count == unique


def test_customer_relationships(db):
    count = db.execute(
        """
        SELECT COUNT(*)
        FROM accounts a
        LEFT JOIN customers c
        ON a.customer_id = c.customer_id
        WHERE c.customer_id IS NULL
        """
    ).fetchone()[0]

    assert count == 0


def test_transaction_relationships(db):
    count = db.execute(
        """
        SELECT COUNT(*)
        FROM transactions t
        LEFT JOIN accounts a
        ON t.account_id = a.account_id
        WHERE a.account_id IS NULL
        OR t.customer_id != a.customer_id
        """
    ).fetchone()[0]

    assert count == 0


def test_settlement_relationships(db):
    count = db.execute(
        """
        SELECT COUNT(*)
        FROM settlements s
        LEFT JOIN transactions t
        ON s.transaction_id = t.transaction_id
        WHERE t.transaction_id IS NULL
        """
    ).fetchone()[0]

    assert count == 0


def test_loan_relationships(db):
    count = db.execute(
        """
        SELECT COUNT(*)
        FROM repayments r
        LEFT JOIN loans l
        ON r.loan_id = l.loan_id
        WHERE l.loan_id IS NULL
        """
    ).fetchone()[0]

    assert count == 0


def test_positive_transaction_amounts(db):
    count = db.execute(
        """
        SELECT COUNT(*)
        FROM transactions
        WHERE amount_paise <= 0
        """
    ).fetchone()[0]

    assert count == 0


def test_expected_settlement_calculations(db):
    count = db.execute(
        """
        SELECT COUNT(*)
        FROM transactions
        WHERE settlement_required
        AND expected_settlement_paise
            != amount_paise - fee_paise
        """
    ).fetchone()[0]

    assert count == 0


def test_missing_settlements(db):
    count = db.execute(
        """
        SELECT COUNT(*)
        FROM transactions t
        LEFT JOIN settlements s
        ON t.transaction_id = s.transaction_id
        WHERE t.settlement_required
        AND s.settlement_id IS NULL
        """
    ).fetchone()[0]

    assert count == 40


def test_duplicate_settlements(db):
    count = db.execute(
        """
        SELECT COUNT(*)
        FROM (
            SELECT transaction_id
            FROM settlements
            GROUP BY transaction_id
            HAVING COUNT(*) > 1
        )
        """
    ).fetchone()[0]

    assert count == 40


def test_settlement_mismatches(db):
    count = db.execute(
        """
        SELECT COUNT(DISTINCT t.transaction_id)
        FROM transactions t
        JOIN settlements s
        ON t.transaction_id = s.transaction_id
        WHERE ABS(
            t.expected_settlement_paise - s.amount_paise
        ) > 100
        """
    ).fetchone()[0]

    assert count == 40


def test_delayed_settlements(db):
    count = db.execute(
        """
        SELECT COUNT(DISTINCT t.transaction_id)
        FROM transactions t
        JOIN settlements s
        ON t.transaction_id = s.transaction_id
        WHERE s.settled_at > t.settlement_due_at
        """
    ).fetchone()[0]

    assert count == 40


def test_loan_outstanding_balance(db):
    count = db.execute(
        """
        SELECT COUNT(*)
        FROM (
            SELECT
                l.loan_id,
                l.principal_paise,
                l.outstanding_paise,
                SUM(r.paid_amount_paise) AS total_paid
            FROM loans l
            JOIN repayments r
            ON l.loan_id = r.loan_id
            GROUP BY
                l.loan_id,
                l.principal_paise,
                l.outstanding_paise
        )
        WHERE principal_paise - total_paid
            != outstanding_paise
        """
    ).fetchone()[0]

    assert count == 0


def test_duplicate_payment_references(db):
    count = db.execute(
        """
        SELECT COUNT(*)
        FROM (
            SELECT payment_reference
            FROM transactions
            GROUP BY payment_reference
            HAVING COUNT(*) > 1
        )
        """
    ).fetchone()[0]

    assert count == 60


def test_fraud_ground_truth():
    frame = pd.read_csv(DATA_DIR / "ground_truth" / "fraud.csv")

    assert len(frame) == 120
    assert frame["transaction_id"].is_unique


def test_reconciliation_ground_truth():
    frame = pd.read_csv(DATA_DIR / "ground_truth" / "reconciliation.csv")

    assert len(frame) == 160
    assert frame["scenario"].nunique() == 4

    assert all(count == 40 for count in frame["scenario"].value_counts())


def test_credit_ground_truth():
    frame = pd.read_csv(DATA_DIR / "ground_truth" / "credit.csv")

    assert len(frame) == 500
    assert frame["loan_id"].is_unique
    assert set(frame["high_risk"]) == {0, 1}


def test_ground_truth_not_in_database(db):
    tables = {row[0] for row in db.execute("SHOW TABLES").fetchall()}

    assert "fraud_ground_truth" not in tables
    assert "reconciliation_ground_truth" not in tables
    assert "credit_ground_truth" not in tables

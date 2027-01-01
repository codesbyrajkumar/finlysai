import pytest

from finlysai.sql.executor import execute_sql
from finlysai.sql.validator import (
    SQLValidationError,
    validate_sql,
)


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM transactions",
        "DROP TABLE customers",
        "UPDATE accounts SET status = 'CLOSED'",
        "CREATE TABLE test(id INT)",
        "SELECT * FROM transactions; DROP TABLE accounts",
        "SELECT * FROM read_csv('/etc/passwd')",
        "SELECT * FROM read_parquet('data.parquet')",
        "SELECT * FROM sqlite_scan('test.db', 'users')",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM ground_truth",
        "ATTACH 'test.db' AS external_db",
        "PRAGMA database_list",
        "INSTALL httpfs",
        "SELECT * FROM transactions CROSS JOIN accounts",
        "SELECT * FROM (SELECT * FROM transactions) t",
        "SELECT * FROM transactions LIMIT -1",
        "SELECT * FROM transactions LIMIT 0",
        "SELECT * FROM transactions OFFSET 100",
    ],
)
def test_blocked_queries(sql):
    with pytest.raises(SQLValidationError):
        validate_sql(sql)


def test_transaction_query():
    result = execute_sql("SELECT COUNT(*) AS total FROM transactions")

    assert result["rows"][0]["total"] == 10000


def test_row_limit():
    result = execute_sql("SELECT * FROM customers")
    assert result["row_count"] == 200


def test_requested_limit():
    result = execute_sql("SELECT * FROM customers LIMIT 10")

    assert result["row_count"] == 10


def test_limit_clamping():
    result = execute_sql("SELECT * FROM customers LIMIT 10000")

    assert result["row_count"] == 200


def test_filter():
    result = execute_sql(
        """
        SELECT COUNT(*) AS total
        FROM transactions
        WHERE status = 'SUCCESS'
        """
    )

    assert result["rows"][0]["total"] == 9334


def test_grouping():
    result = execute_sql(
        """
        SELECT gateway, COUNT(*) AS total
        FROM transactions
        GROUP BY gateway
        ORDER BY total DESC
        """
    )

    assert result["row_count"] == 3


def test_join():
    result = execute_sql(
        """
        SELECT c.customer_id, a.account_id
        FROM customers c
        JOIN accounts a
        ON c.customer_id = a.customer_id
        LIMIT 20
        """
    )

    assert result["row_count"] == 20

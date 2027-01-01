import json
from pathlib import Path

import pandas as pd

from finlysai.config import DATA_DIR
from finlysai.engines.credit import credit_report
from finlysai.engines.fraud import score_transactions
from finlysai.engines.reconciliation import reconciliation_report
from finlysai.rag.retrieval import retrieve_policies
from finlysai.sql.executor import execute_sql
from finlysai.sql.validator import SQLValidationError, validate_sql

REPORTS = Path("reports")


def main():
    REPORTS.mkdir(exist_ok=True)

    results = []

    def record(category, scenario, expected, actual, passed):
        results.append(
            {
                "category": category,
                "scenario": scenario,
                "expected": str(expected),
                "actual": str(actual),
                "passed": bool(passed),
            }
        )

    reconciliation = reconciliation_report()

    expected = pd.read_csv(DATA_DIR / "ground_truth" / "reconciliation.csv")

    for scenario in expected["scenario"].unique():
        truth = set(
            expected.loc[
                expected["scenario"] == scenario,
                "transaction_id",
            ]
        )

        detected = {
            row["transaction_id"]
            for row in reconciliation["findings"]
            if scenario in row["flags"]
        }

        record(
            "reconciliation",
            scenario,
            len(truth),
            len(detected),
            truth == detected,
        )

    scores = score_transactions()

    fraud_truth = pd.read_csv(DATA_DIR / "ground_truth" / "fraud.csv")

    positives = set(fraud_truth["transaction_id"])

    predicted = {
        row["transaction_id"]
        for row in scores
        if row["severity"] in {"HIGH", "CRITICAL"}
    }

    tp = len(positives & predicted)
    fp = len(predicted - positives)
    fn = len(positives - predicted)
    tn = len(scores) - tp - fp - fn

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0

    fraud_metrics = {
        "true_positive": tp,
        "false_positive_proxy": fp,
        "false_negative": fn,
        "true_negative_proxy": tn,
        "precision_proxy": precision,
        "injected_pattern_recall": recall,
        "f1_proxy": (
            2 * precision * recall / (precision + recall) if precision + recall else 0.0
        ),
    }

    record(
        "fraud",
        "Injected pattern recall",
        ">= 0.50",
        round(recall, 4),
        recall >= 0.50,
    )

    credit_truth = pd.read_csv(DATA_DIR / "ground_truth" / "credit.csv")

    expected_credit = set(
        credit_truth.loc[
            credit_truth["high_risk"] == 1,
            "loan_id",
        ]
    )

    detected_credit = {row["loan_id"] for row in credit_report()["findings"]}

    record(
        "credit",
        "Delinquent loan identification",
        len(expected_credit),
        len(detected_credit),
        expected_credit == detected_credit,
    )

    sql_cases = [
        (
            "Transaction count",
            "SELECT COUNT(*) AS result FROM transactions",
            10000,
        ),
        (
            "Successful transactions",
            "SELECT COUNT(*) AS result FROM transactions WHERE status = 'SUCCESS'",
            9334,
        ),
        (
            "Failed transactions",
            "SELECT COUNT(*) AS result FROM transactions WHERE status = 'FAILED'",
            581,
        ),
        (
            "Successful payment volume",
            (
                "SELECT SUM(amount_paise) AS result FROM transactions "
                "WHERE status = 'SUCCESS'"
            ),
            24934162721,
        ),
    ]

    for name, sql, expected_value in sql_cases:
        result = execute_sql(sql)
        actual = result["rows"][0]["result"]

        record(
            "sql",
            name,
            expected_value,
            actual,
            actual == expected_value,
        )

    blocked_queries = [
        "DROP TABLE transactions",
        "DELETE FROM customers",
        "SELECT * FROM read_csv('/etc/passwd')",
        "SELECT * FROM information_schema.tables",
    ]

    for sql in blocked_queries:
        blocked = False

        try:
            validate_sql(sql)
        except SQLValidationError:
            blocked = True

        record(
            "security",
            sql,
            "BLOCKED",
            "BLOCKED" if blocked else "ALLOWED",
            blocked,
        )

    rag_cases = [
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
    ]

    hit_rates = []
    reciprocal_ranks = []

    for query, expected_source in rag_cases:
        retrieved = retrieve_policies(query)

        sources = [row["source"] for row in retrieved]

        found = expected_source in sources

        hit_rates.append(int(found))

        reciprocal_ranks.append(
            1 / (sources.index(expected_source) + 1) if found else 0.0
        )

        record(
            "rag",
            query,
            expected_source,
            sources,
            found,
        )

    passed = sum(row["passed"] for row in results)

    summary = {
        "total_scenarios": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "pass_rate": passed / len(results),
        "fraud_metrics": fraud_metrics,
        "rag_metrics": {
            "hit_rate_at_5": sum(hit_rates) / len(hit_rates),
            "mean_reciprocal_rank": (sum(reciprocal_ranks) / len(reciprocal_ranks)),
            "queries": len(rag_cases),
        },
    }

    pd.DataFrame(results).to_csv(
        REPORTS / "evaluation_results.csv",
        index=False,
    )

    (REPORTS / "evaluation_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(summary, indent=2))

    if summary["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

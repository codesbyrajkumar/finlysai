from collections import Counter
from datetime import datetime

from finlysai.config import get_customer_config
from finlysai.engines.common import query_records


def reconciliation_report() -> dict:
    config = get_customer_config()
    tolerance = config["reconciliation"]["tolerance_paise"]
    as_of = datetime.fromisoformat(config["dataset"]["as_of"])

    records = query_records(
        """
        SELECT
            t.transaction_id,
            t.gateway,
            t.expected_settlement_paise,
            t.settlement_due_at,
            COUNT(s.settlement_id) AS settlement_count,
            COALESCE(SUM(s.amount_paise), 0)
                AS actual_settlement_paise,
            COALESCE(
                MAX(ABS(
                    s.amount_paise - t.expected_settlement_paise
                )), 0
            ) AS maximum_amount_error_paise,
            MAX(s.settled_at) AS latest_settlement_at
        FROM transactions t
        LEFT JOIN settlements s
            ON t.transaction_id = s.transaction_id
            AND s.status = 'SETTLED'
            AND s.settled_at <= ?
        WHERE t.settlement_required
            AND t.status = 'SUCCESS'
            AND t.settlement_due_at <= ?
        GROUP BY
            t.transaction_id,
            t.gateway,
            t.expected_settlement_paise,
            t.settlement_due_at
        ORDER BY t.transaction_id
        """,
        [as_of, as_of],
    )

    findings = []
    counts = Counter()
    discrepancy = 0

    for record in records:
        flags = []

        if record["settlement_count"] == 0:
            flags.append("MISSING_SETTLEMENT")

        if record["settlement_count"] > 1:
            flags.append("DUPLICATE_SETTLEMENT")

        if record["maximum_amount_error_paise"] > tolerance:
            flags.append("AMOUNT_MISMATCH")

        settled_at = record["latest_settlement_at"]

        if settled_at and settled_at > record["settlement_due_at"]:
            flags.append("DELAYED_SETTLEMENT")

        if not flags:
            continue

        difference = (
            record["actual_settlement_paise"] - record["expected_settlement_paise"]
        )

        record["difference_paise"] = difference
        record["flags"] = flags

        discrepancy += abs(difference)
        counts.update(flags)
        findings.append(record)

    return {
        "transactions_checked": len(records),
        "reconciled_transactions": len(records) - len(findings),
        "exception_transactions": len(findings),
        "missing_settlements": counts["MISSING_SETTLEMENT"],
        "duplicate_settlements": counts["DUPLICATE_SETTLEMENT"],
        "amount_mismatches": counts["AMOUNT_MISMATCH"],
        "delayed_settlements": counts["DELAYED_SETTLEMENT"],
        "absolute_discrepancy_paise": discrepancy,
        "findings": findings,
    }

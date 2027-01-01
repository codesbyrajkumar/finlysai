from collections import Counter
from datetime import datetime

from finlysai.config import get_customer_config
from finlysai.engines.common import query_records


def credit_report() -> dict:
    config = get_customer_config()
    rules = config["credit"]
    as_of = datetime.fromisoformat(config["dataset"]["as_of"])

    records = query_records(
        """
        WITH snapshot AS (
            SELECT CAST(? AS TIMESTAMP) AS as_of
        )
        SELECT
            l.loan_id,
            l.customer_id,
            l.loan_type,
            l.principal_paise,
            l.outstanding_paise,
            COALESCE(
                SUM(
                    CASE
                        WHEN r.due_at <= snapshot.as_of
                        THEN GREATEST(
                            r.due_amount_paise - r.paid_amount_paise,
                            0
                        )
                        ELSE 0
                    END
                ), 0
            ) AS overdue_paise,
            COUNT(*) FILTER (
                WHERE r.due_at <= snapshot.as_of
                AND r.paid_amount_paise = 0
            ) AS missed_repayments,
            COALESCE(
                MAX(
                    CASE
                        WHEN r.due_at <= snapshot.as_of
                        AND r.paid_amount_paise < r.due_amount_paise
                        THEN DATE_DIFF(
                            'day',
                            r.due_at,
                            snapshot.as_of
                        )
                        ELSE 0
                    END
                ), 0
            ) AS days_past_due
        FROM loans l
        CROSS JOIN snapshot
        LEFT JOIN repayments r
            ON l.loan_id = r.loan_id
        GROUP BY
            l.loan_id,
            l.customer_id,
            l.loan_type,
            l.principal_paise,
            l.outstanding_paise
        ORDER BY days_past_due DESC, l.loan_id
        """,
        [as_of],
    )

    counts = Counter()
    buckets = Counter()
    findings = []

    for record in records:
        dpd = record["days_past_due"]

        if dpd >= 90:
            bucket = "90+"
        elif dpd >= 60:
            bucket = "60-89"
        elif dpd >= 30:
            bucket = "30-59"
        elif dpd > 0:
            bucket = "1-29"
        else:
            bucket = "CURRENT"

        record["delinquency_bucket"] = bucket

        if dpd >= rules["critical_risk_dpd"]:
            severity = "CRITICAL"
        elif dpd >= rules["high_risk_dpd"]:
            severity = "HIGH"
        elif dpd > 0:
            severity = "MEDIUM"
        else:
            severity = "LOW"

        record["severity"] = severity

        record["high_exposure"] = (
            record["outstanding_paise"] >= rules["high_exposure_paise"]
        )

        record["repeated_missed_repayments"] = (
            record["missed_repayments"] >= rules["missed_repayment_threshold"]
        )

        counts[severity] += 1
        buckets[bucket] += 1

        if severity in {"HIGH", "CRITICAL"}:
            findings.append(record)

    portfolio = sum(record["outstanding_paise"] for record in records)

    risk_exposure = sum(record["outstanding_paise"] for record in findings)

    return {
        "total_loans": len(records),
        "portfolio_outstanding_paise": portfolio,
        "overdue_amount_paise": sum(record["overdue_paise"] for record in records),
        "high_risk_loans": counts["HIGH"],
        "critical_risk_loans": counts["CRITICAL"],
        "high_risk_exposure_paise": risk_exposure,
        "high_risk_exposure_ratio": (risk_exposure / portfolio if portfolio else 0.0),
        "high_exposure_loans": sum(record["high_exposure"] for record in records),
        "delinquency_buckets": dict(buckets),
        "findings": findings,
    }

from collections import Counter

from finlysai.config import get_customer_config
from finlysai.engines.common import query_records


def score_transactions() -> list[dict]:
    config = get_customer_config()["fraud"]
    weights = config["weights"]
    minutes = int(config["velocity_window_minutes"])

    records = query_records(
        f"""
        SELECT
            transaction_id,
            account_id,
            customer_id,
            payment_reference,
            amount_paise,
            new_device,
            status,
            transaction_at,
            EXTRACT(HOUR FROM transaction_at) AS hour,
            COUNT(*) OVER (
                PARTITION BY account_id
                ORDER BY transaction_at
                RANGE BETWEEN INTERVAL '{minutes} minutes'
                PRECEDING AND CURRENT ROW
            ) AS recent_transactions,
            COUNT(*) FILTER (
                WHERE status = 'FAILED'
            ) OVER (
                PARTITION BY account_id
                ORDER BY transaction_at
                RANGE BETWEEN INTERVAL '{minutes} minutes'
                PRECEDING AND CURRENT ROW
            ) AS recent_failures,
            ROW_NUMBER() OVER (
                PARTITION BY payment_reference
                ORDER BY transaction_at, transaction_id
            ) AS reference_occurrence,
            COALESCE(
                SUM(amount_paise) OVER (
                    PARTITION BY account_id
                    ORDER BY transaction_at, transaction_id
                    ROWS BETWEEN UNBOUNDED PRECEDING
                    AND 1 PRECEDING
                ), 0
            ) AS historical_amount_sum,
            COUNT(*) OVER (
                PARTITION BY account_id
                ORDER BY transaction_at, transaction_id
                ROWS BETWEEN UNBOUNDED PRECEDING
                AND 1 PRECEDING
            ) AS historical_transactions
        FROM transactions
        ORDER BY transaction_at, transaction_id
        """
    )

    severity = config["severity"]

    for record in records:
        reasons = []

        if record["amount_paise"] >= config["large_amount_paise"]:
            reasons.append("large_amount")

        if record["recent_transactions"] >= config["velocity_threshold"]:
            reasons.append("high_velocity")

        if record["reference_occurrence"] > 1:
            reasons.append("duplicate_payment")

        if record["recent_failures"] >= config["failed_attempt_threshold"]:
            reasons.append("failed_attempts")

        history_count = record["historical_transactions"]
        history_sum = record["historical_amount_sum"]

        if (
            history_count >= 3
            and record["amount_paise"] * history_count
            > history_sum * config["historical_amount_multiplier"]
        ):
            reasons.append("unusual_amount")

        if record["new_device"]:
            reasons.append("new_device")

        if record["hour"] < 5:
            reasons.append("unusual_timing")

        score = min(
            100,
            sum(weights[reason] for reason in reasons),
        )

        if score >= severity["critical"]:
            level = "CRITICAL"
        elif score >= severity["high"]:
            level = "HIGH"
        elif score >= severity["medium"]:
            level = "MEDIUM"
        else:
            level = "LOW"

        record["risk_score"] = score
        record["severity"] = level
        record["reasons"] = reasons

    return records


def fraud_report() -> dict:
    records = score_transactions()

    counts = Counter(record["severity"] for record in records)

    findings = [
        record for record in records if record["severity"] in {"HIGH", "CRITICAL"}
    ]

    findings.sort(
        key=lambda record: (
            -record["risk_score"],
            -record["amount_paise"],
            record["transaction_id"],
        )
    )

    return {
        "transactions_scored": len(records),
        "low_risk": counts["LOW"],
        "medium_risk": counts["MEDIUM"],
        "high_risk": counts["HIGH"],
        "critical_risk": counts["CRITICAL"],
        "flagged_transactions": len(findings),
        "flagged_transaction_volume_paise": sum(
            record["amount_paise"] for record in findings
        ),
        "findings": findings[:200],
        "findings_truncated": len(findings) > 200,
    }

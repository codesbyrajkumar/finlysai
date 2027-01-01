from finlysai.config import get_customer_config
from finlysai.engines.common import query_records
from finlysai.engines.reconciliation import reconciliation_report


def operational_report() -> dict:
    rules = get_customer_config()["operational"]

    gateways = query_records(
        """
        SELECT
            gateway,
            COUNT(*) AS transactions,
            COUNT(*) FILTER (
                WHERE status = 'FAILED'
            ) AS failed_transactions,
            AVG(latency_ms) AS average_latency_ms,
            QUANTILE_CONT(
                latency_ms, 0.95
            ) AS p95_latency_ms,
            COUNT(*) FILTER (
                WHERE latency_ms > ?
            ) AS high_latency_transactions
        FROM transactions
        GROUP BY gateway
        ORDER BY gateway
        """,
        [rules["latency_threshold_ms"]],
    )

    alerts = []

    for gateway in gateways:
        gateway["failure_rate"] = (
            gateway["failed_transactions"] / gateway["transactions"]
        )

        flags = []

        if gateway["failure_rate"] >= rules["gateway_failure_rate"]:
            flags.append("HIGH_FAILURE_RATE")

        if gateway["p95_latency_ms"] > rules["latency_threshold_ms"]:
            flags.append("HIGH_LATENCY")

        gateway["flags"] = flags

        if flags:
            alerts.append(gateway)

    reconciliation = reconciliation_report()
    backlog = reconciliation["missing_settlements"]

    return {
        "gateways": gateways,
        "gateway_alerts": alerts,
        "high_latency_transactions": sum(
            gateway["high_latency_transactions"] for gateway in gateways
        ),
        "settlement_backlog": backlog,
        "backlog_alert": (backlog >= rules["reconciliation_backlog_threshold"]),
    }

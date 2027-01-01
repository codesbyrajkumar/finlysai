from finlysai.engines.common import query_one, query_records


def financial_summary() -> dict:
    result = query_one(
        """
        SELECT
            COUNT(*) AS total_transactions,
            COUNT(*) FILTER (
                WHERE status = 'SUCCESS'
            ) AS successful_transactions,
            COUNT(*) FILTER (
                WHERE status = 'FAILED'
            ) AS failed_transactions,
            COUNT(*) FILTER (
                WHERE status = 'PENDING'
            ) AS pending_transactions,
            COALESCE(
                SUM(amount_paise) FILTER (
                    WHERE status = 'SUCCESS'
                ), 0
            ) AS successful_volume_paise,
            COALESCE(
                SUM(fee_paise) FILTER (
                    WHERE status = 'SUCCESS'
                ), 0
            ) AS total_fees_paise,
            COUNT(DISTINCT customer_id) AS active_customers
        FROM transactions
        """
    )

    total = result["total_transactions"]

    result["success_rate"] = result["successful_transactions"] / total if total else 0.0

    return result


def gateway_summary() -> list[dict]:
    return query_records(
        """
        SELECT
            gateway,
            COUNT(*) AS transactions,
            COUNT(*) FILTER (
                WHERE status = 'SUCCESS'
            ) AS successful,
            COUNT(*) FILTER (
                WHERE status = 'FAILED'
            ) AS failed,
            COALESCE(
                SUM(amount_paise) FILTER (
                    WHERE status = 'SUCCESS'
                ), 0
            ) AS successful_volume_paise,
            SUM(fee_paise) AS fees_paise,
            AVG(latency_ms) AS average_latency_ms
        FROM transactions
        GROUP BY gateway
        ORDER BY transactions DESC
        """
    )


def payment_method_summary() -> list[dict]:
    return query_records(
        """
        SELECT
            payment_method,
            COUNT(*) AS transactions,
            COUNT(*) FILTER (
                WHERE status = 'SUCCESS'
            ) AS successful,
            COALESCE(
                SUM(amount_paise) FILTER (
                    WHERE status = 'SUCCESS'
                ), 0
            ) AS successful_volume_paise
        FROM transactions
        GROUP BY payment_method
        ORDER BY successful_volume_paise DESC
        """
    )


def daily_transaction_summary() -> list[dict]:
    return query_records(
        """
        SELECT
            CAST(transaction_at AS DATE) AS transaction_date,
            COUNT(*) AS transactions,
            COUNT(*) FILTER (
                WHERE status = 'SUCCESS'
            ) AS successful,
            COALESCE(
                SUM(amount_paise) FILTER (
                    WHERE status = 'SUCCESS'
                ), 0
            ) AS successful_volume_paise
        FROM transactions
        GROUP BY transaction_date
        ORDER BY transaction_date
        """
    )

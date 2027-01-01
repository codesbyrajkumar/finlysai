from finlysai.config import get_settings
from finlysai.database import operational_connection


def list_records(
    table: str,
    limit: int = 100,
    status: str | None = None,
) -> list[dict]:
    ordering = {
        "workflows": "created_at",
        "approvals": "requested_at",
        "cases": "created_at",
        "executions": "executed_at",
        "audit_events": "timestamp",
    }

    if table not in ordering:
        raise ValueError("Unsupported record type")

    limit = max(1, min(limit, 200))

    sql = f"SELECT * FROM {table} WHERE customer_id = ?"

    parameters = [get_settings().customer_id]

    if status is not None:
        if table == "executions":
            raise ValueError("Unsupported status filter")

        sql += " AND status = ?"
        parameters.append(status)

    sql += f" ORDER BY {ordering[table]} DESC LIMIT ?"
    parameters.append(limit)

    with operational_connection() as connection:
        rows = connection.execute(
            sql,
            parameters,
        ).fetchall()

    return [dict(row) for row in rows]


def operational_counts() -> dict:
    customer = get_settings().customer_id

    with operational_connection() as connection:
        result = connection.execute(
            """
            SELECT
                (
                    SELECT COUNT(*)
                    FROM workflows
                    WHERE customer_id = ?
                ) AS workflows,
                (
                    SELECT COUNT(*)
                    FROM approvals
                    WHERE customer_id = ?
                    AND status = 'PENDING'
                ) AS pending_approvals,
                (
                    SELECT COUNT(*)
                    FROM cases
                    WHERE customer_id = ?
                    AND status = 'OPEN'
                ) AS open_cases,
                (
                    SELECT COUNT(*)
                    FROM executions
                    WHERE customer_id = ?
                ) AS executions,
                (
                    SELECT COUNT(*)
                    FROM audit_events
                    WHERE customer_id = ?
                ) AS audit_events
            """,
            (customer,) * 5,
        ).fetchone()

    return dict(result)

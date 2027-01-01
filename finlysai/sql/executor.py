from threading import Timer
from time import perf_counter

import duckdb

from finlysai.config import get_customer_config
from finlysai.database import analytical_connection
from finlysai.sql.validator import validate_sql


class SQLExecutionError(RuntimeError):
    pass


def execute_sql(sql: str) -> dict:
    validated = validate_sql(sql)
    timeout = get_customer_config()["sql"]["timeout_seconds"]

    started = perf_counter()

    with analytical_connection(read_only=True) as connection:
        timer = Timer(timeout, connection.interrupt)
        timer.daemon = True
        timer.start()

        try:
            cursor = connection.execute(validated)

            columns = [column[0] for column in cursor.description]

            records = cursor.fetchall()

        except duckdb.Error as exc:
            raise SQLExecutionError("Analytical query failed") from exc

        finally:
            timer.cancel()
            timer.join()

    return {
        "sql": validated,
        "columns": columns,
        "rows": [dict(zip(columns, record, strict=True)) for record in records],
        "row_count": len(records),
        "latency_ms": round((perf_counter() - started) * 1000, 2),
    }

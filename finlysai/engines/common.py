from finlysai.database import analytical_connection


def query_records(sql: str, parameters=None) -> list[dict]:
    with analytical_connection() as connection:
        cursor = connection.execute(sql, parameters or [])
        columns = [column[0] for column in cursor.description]

        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def query_one(sql: str, parameters=None) -> dict:
    records = query_records(sql, parameters)
    return records[0] if records else {}

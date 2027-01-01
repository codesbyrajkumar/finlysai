import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from finlysai.config import get_customer_config, get_settings


class SQLValidationError(ValueError):
    pass


ALLOWED_NODES = {
    "select",
    "from",
    "table",
    "identifier",
    "column",
    "alias",
    "tablealias",
    "where",
    "group",
    "having",
    "order",
    "ordered",
    "limit",
    "literal",
    "star",
    "join",
    "and",
    "or",
    "not",
    "eq",
    "neq",
    "gt",
    "gte",
    "lt",
    "lte",
    "is",
    "null",
    "boolean",
    "in",
    "between",
    "like",
    "ilike",
    "paren",
    "add",
    "sub",
    "mul",
    "div",
    "intdiv",
    "neg",
    "mod",
    "distinct",
    "count",
    "sum",
    "avg",
    "min",
    "max",
    "coalesce",
    "case",
    "if",
    "cast",
    "datatype",
    "abs",
    "round",
    "filter",
    "extract",
    "date",
    "datetrunc",
    "timestamptrunc",
    "var",
}


def validate_sql(sql: str) -> str:
    config = get_customer_config()["sql"]
    settings = get_settings()

    if not sql.strip():
        raise SQLValidationError("Empty SQL query")

    if len(sql) > config["max_length"]:
        raise SQLValidationError("SQL query exceeds length limit")

    try:
        statements = sqlglot.parse(sql, read="duckdb")
    except SqlglotError as exc:
        raise SQLValidationError("Invalid SQL syntax") from exc

    if len(statements) != 1:
        raise SQLValidationError("Only one SQL statement is permitted")

    tree = statements[0]

    if not isinstance(tree, exp.Select):
        raise SQLValidationError("Only SELECT queries are permitted")

    if len(list(tree.find_all(exp.Select))) != 1:
        raise SQLValidationError("Nested SELECT queries are prohibited")

    for node in tree.walk():
        if node.key not in ALLOWED_NODES:
            raise SQLValidationError(f"Unsupported SQL expression: {node.key}")

    tables = list(tree.find_all(exp.Table))

    if not tables:
        raise SQLValidationError("A permitted table is required")

    if len(tables) > 3:
        raise SQLValidationError("Too many table references")

    allowed_tables = set(config["allowed_tables"])

    for table in tables:
        if not isinstance(table.this, exp.Identifier):
            raise SQLValidationError("Table functions are prohibited")

        if table.db or table.catalog:
            raise SQLValidationError("Qualified external tables are prohibited")

        if table.name.lower() not in allowed_tables:
            raise SQLValidationError(f"Unauthorized table: {table.name}")

    for join in tree.find_all(exp.Join):
        if join.args.get("on") is None:
            raise SQLValidationError("Joins require an explicit ON condition")

        if str(join.args.get("kind", "")).upper() == "CROSS":
            raise SQLValidationError("Cross joins are prohibited")

    max_rows = min(
        settings.max_sql_rows,
        config["max_rows"],
    )

    limit = tree.args.get("limit")

    if limit is not None:
        value = limit.expression

        if not isinstance(value, exp.Literal) or not value.is_int:
            raise SQLValidationError("LIMIT must be an integer literal")

        requested = int(value.this)

        if requested < 1:
            raise SQLValidationError("LIMIT must be positive")

        max_rows = min(max_rows, requested)

    tree.set(
        "limit",
        exp.Limit(expression=exp.Literal.number(max_rows)),
    )

    return tree.sql(dialect="duckdb", comments=False)

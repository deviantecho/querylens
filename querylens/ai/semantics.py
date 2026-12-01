"""Conservative checks for explicit question constraints, not a general SQL proof."""

import re

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope

from querylens.errors import QueryError


class SemanticGuardError(QueryError):
    """A draft contradicts a supported, explicit question constraint."""


def preflight(question, dataset=None):
    """Reject known unavailable dimensions before spending local inference time."""
    missing = set((dataset or {}).get("unavailable_fields", []))
    missing.update((dataset or {}).get("assumed_fields", []))
    patterns = {
        "channel": r"\b(channel|web|mobile|partner)\b",
        "region": r"\b(region|geograph(?:y|ical))\b",
        "segment": r"\b(customer segment|business customers|consumer customers)\b",
        "customer_name": r"\b(top|rank|customer names?)\b",
        "refund_amount": r"\b(actual.*refund|refund (?:rate|amount)|refunded)\b",
    }
    for field in sorted(missing):
        if field in patterns and re.search(patterns[field], question, re.I):
            raise SemanticGuardError(
                f"This dataset does not provide {field}. Supply that column before asking this question."
            )


def _mandatory_equalities(node):
    if isinstance(node, exp.Paren):
        return _mandatory_equalities(node.this)
    if isinstance(node, exp.And):
        return _mandatory_equalities(node.this) + _mandatory_equalities(node.expression)
    if isinstance(node, exp.EQ):
        for column, literal in [(node.this, node.expression), (node.expression, node.this)]:
            if (
                isinstance(column, exp.Column)
                and isinstance(literal, exp.Literal)
                and literal.is_string
            ):
                return [(column, literal.this.casefold())]
    return []


def validate_constraints(question, sql, dataset=None):
    """Require explicit region/channel equalities on every direct orders scope.

    Conditional aggregates and filters in outer CTEs can be valid but are deliberately
    not certified by this narrow checker. A rejection may trigger one repair; no SQL
    is silently rewritten, and manual SQL is outside this question-to-draft check.
    """
    dimensions = {
        "channel": (dataset or {}).get("channels", ["Web", "Mobile", "Partner"]),
        "region": (dataset or {}).get("regions", ["North", "South", "East", "West"]),
    }
    requested = []
    for field, values in dimensions.items():
        found = [
            value
            for value in values
            if value != "Unspecified"
            and re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", question, re.I)
        ]
        # Multi-value questions require richer logic and are left to normal validation.
        if len(found) == 1:
            requested.append((field, found[0]))
    average = bool(
        re.search(r"\b(average|mean)\b", question, re.I)
        and re.search(r"\b(order|invoice)s?\b", question, re.I)
    )
    tree = sqlglot.parse_one(sql, read="duckdb")
    for scope in traverse_scope(tree):
        sources = {
            alias: source.name.lower()
            for alias, source in scope.sources.items()
            if isinstance(source, exp.Table)
        }
        if "orders" not in sources.values() or not isinstance(scope.expression, exp.Select):
            continue
        where = scope.expression.args.get("where")
        equalities = _mandatory_equalities(where.this) if where else []

        def required(field, value):
            table = "customers" if field == "region" else "orders"
            return any(
                column.name.lower() == field
                and literal == value.casefold()
                and (not column.table or sources.get(column.table) == table)
                for column, literal in equalities
            )

        for field, value in requested:
            if not required(field, value):
                raise SemanticGuardError(
                    f"The question restricts {field} to {value!r}, but this orders query does not. Apply the requested equality in WHERE before aggregation, with the appropriate customer join for region."
                )
        direct_avg = any(
            isinstance(node.this, exp.Column) and node.this.name.lower() == "net_revenue"
            for node in scope.expression.find_all(exp.Avg)
        )
        if average and direct_avg and not required("status", "completed"):
            raise SemanticGuardError(
                "Average net order value must exclude cancelled orders. Use AVG(net_revenue) with status = 'completed' in WHERE, together with all requested filters."
            )

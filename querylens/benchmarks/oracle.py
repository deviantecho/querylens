"""Independent Decimal-based answers; does not execute generated or reference SQL."""

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal


def rounded(value):
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def expected(case, rows):
    spec = case["spec"]
    filters = spec.get("filters", {})
    selected = [
        r
        for r in rows
        if all(
            (
                r["region"] == value
                if key == "region"
                else r["order_date"].isoformat() >= value
                if key == "start"
                else r["order_date"].isoformat() < value
                if key == "end"
                else r["gross_amount"] >= Decimal(str(value))
                if key == "minimum"
                else r["status"] == value
            )
            for key, value in filters.items()
        )
    ]
    op = spec["operation"]
    if op == "count":
        return [[len(selected)]]
    if op == "buyers":
        return [[len({r["customer_id"] for r in selected})]]
    if op in {"revenue", "gross", "average", "minimum", "maximum"}:
        values = [
            r["gross_amount"] if op in {"gross", "minimum", "maximum"} else r["net_revenue"]
            for r in selected
        ]
        if not values:
            return [[None]]
        value = (
            sum(values) / len(values)
            if op == "average"
            else min(values)
            if op == "minimum"
            else max(values)
            if op == "maximum"
            else sum(values)
        )
        return [[rounded(value)]]
    groups = defaultdict(lambda: [Decimal(0), 0])
    for row in selected:
        key = (
            row["customer_name"]
            if op == "top"
            else row["region"]
            if spec["group"] == "region"
            else row["order_date"].replace(day=1).isoformat() + "T00:00:00"
        )
        groups[key][0] += row["net_revenue"]
        groups[key][1] += 1
    result = [
        [key, value[1] if spec.get("measure") == "count" else rounded(value[0])]
        for key, value in groups.items()
    ]
    result.sort(key=(lambda r: r[0]) if spec.get("group") == "month" else lambda r: (-r[1], r[0]))
    return result[: spec["limit"]] if op == "top" else result


def reference_sql(spec):
    operation = spec["operation"]
    where = []
    for key, value in spec.get("filters", {}).items():
        quoted = "'" + str(value).replace("'", "''") + "'"
        where.append(
            {
                "region": f"c.region = {quoted}",
                "start": f"o.order_date >= DATE {quoted}",
                "end": f"o.order_date < DATE {quoted}",
                "minimum": f"o.gross_amount >= {float(value) if key == 'minimum' else 0}",
                "status": f"o.status = {quoted}",
            }[key]
        )
    expressions = {
        "revenue": "ROUND(SUM(o.net_revenue), 2)",
        "gross": "ROUND(SUM(o.gross_amount), 2)",
        "count": "COUNT(*)",
        "average": "ROUND(AVG(o.net_revenue), 2)",
        "buyers": "COUNT(DISTINCT o.customer_id)",
        "minimum": "ROUND(MIN(o.gross_amount), 2)",
        "maximum": "ROUND(MAX(o.gross_amount), 2)",
    }
    suffix = ""
    if operation in {"group", "top"}:
        key = (
            "c.customer_name"
            if operation == "top"
            else "c.region"
            if spec["group"] == "region"
            else "DATE_TRUNC('month', o.order_date)"
        )
        measure = "COUNT(*)" if spec.get("measure") == "count" else "ROUND(SUM(o.net_revenue), 2)"
        expression = key + ", " + measure
        suffix = " GROUP BY 1 ORDER BY " + ("1" if spec.get("group") == "month" else "2 DESC, 1")
        if operation == "top":
            suffix += " LIMIT " + str(spec["limit"])
    else:
        expression = expressions[operation]
    return (
        "SELECT "
        + expression
        + " FROM orders o JOIN customers c ON o.customer_id = c.customer_id"
        + (" WHERE " + " AND ".join(where) if where else "")
        + suffix
    )

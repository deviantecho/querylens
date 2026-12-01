"""Recreate licensed normalized fixtures from checksum-pinned upstream files."""

import csv
import hashlib
import json
import sqlite3
import sys
import urllib.request
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from querylens.benchmarks.oracle import expected, reference_sql  # noqa: E402

SOURCES = {
    "uci": (
        "uci-retail.xlsx",
        "https://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx",
        "43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d",
    ),
    "chinook": (
        "chinook.sqlite",
        "https://raw.githubusercontent.com/lerocha/chinook-database/7f67772503d71ba90f19283c38e93923addb43fa/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite",
        "7651ba378ac2fcd0dfc3c66fb101f7a7eed3ba39a612ec642b96e20702061f15",
    ),
    "northwind": (
        "northwind.db",
        "https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/4f56e7f5906dfd23b25244c5bfe8fb5da6402efd/dist/northwind.db",
        "2f4f5c68dfcd33ba27373eae48c7a4869800c68095ee0f9f0da494f83382a877",
    ),
}


def money(value):
    return str(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def source(key):
    filename, url, checksum = SOURCES[key]
    path = ROOT / ".querylens" / "benchmark_sources" / filename
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=90) as response:
            data = response.read(50_000_001)
        if len(data) > 50_000_000:
            raise ValueError("Source exceeds 50 MB")
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError("Upstream source checksum changed")
        path.write_bytes(data)
    if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError("Source checksum mismatch")
    return path


def records(key):
    path = source(key)
    if key == "uci":
        from openpyxl import load_workbook

        book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        invoices = {}
        skipped = 0
        for invoice, _, _, quantity, ordered, price, customer, country in book.active.iter_rows(
            min_row=2, values_only=True
        ):
            if (
                not customer
                or not isinstance(quantity, (int, float))
                or not isinstance(price, (int, float))
                or price <= 0
                or quantity == 0
            ):
                skipped += 1
                continue
            invoice = str(invoice)
            status = "cancelled" if invoice.upper().startswith("C") else "completed"
            if quantity < 0 and status != "cancelled":
                skipped += 1
                continue
            identity = str(int(customer)) + "|" + str(country)
            entry = invoices.setdefault(
                invoice, [invoice, identity, ordered.date(), str(country), status, Decimal(0)]
            )
            if entry[1:4] != [identity, ordered.date(), str(country)]:
                raise ValueError("Invoice identity/date is inconsistent")
            entry[5] += abs(Decimal(str(quantity))) * Decimal(str(price))
        book.close()
        return list(invoices.values()), {
            "excluded_source_lines": skipped,
            "retained_invoices_before_sampling": len(invoices),
        }
    with sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if key == "chinook":
            return [
                [
                    str(i),
                    str(c),
                    date.fromisoformat(d[:10]),
                    country,
                    "completed",
                    Decimal(str(total)),
                ]
                for i, c, d, country, total in db.execute(
                    "SELECT i.InvoiceId,i.CustomerId,i.InvoiceDate,c.Country,i.Total FROM Invoice i JOIN Customer c ON c.CustomerId=i.CustomerId"
                )
            ], {"mapping": "One invoice is one order; Customer.Country is region."}
        invoices = {}
        for i, c, d, country, price, quantity, discount in db.execute(
            'SELECT o.OrderID,o.CustomerID,o.OrderDate,c.Country,d.UnitPrice,d.Quantity,d.Discount FROM Orders o JOIN Customers c ON o.CustomerID=c.CustomerID JOIN "Order Details" d ON d.OrderID=o.OrderID WHERE o.ShippedDate IS NOT NULL'
        ):
            entry = invoices.setdefault(
                i, [str(i), c, date.fromisoformat(d[:10]), country, "completed", Decimal(0)]
            )
            entry[5] += Decimal(str(price)) * Decimal(str(quantity)) * (1 - Decimal(str(discount)))
        return list(invoices.values()), {
            "mapping": "Shipped orders only; sum line Quantity*UnitPrice*(1-Discount); exclude freight."
        }


def cases_for(key, rows):
    from querylens.benchmarks.data import read_orders

    data = read_orders(ROOT / "examples" / "benchmark-data" / (key + "-orders.csv"))
    cases = []
    labels = {
        "revenue": "net revenue",
        "count": "number of orders",
        "average": "average net value of completed orders",
        "buyers": "number of distinct customer IDs present in the filtered order records",
    }

    def add(name, question, operation, filters=None, **extra):
        filters = dict(filters or {})
        if operation == "average":
            filters["status"] = "completed"
        spec = {"operation": operation, "filters": filters, **extra}
        case = {
            "id": key + ":" + name,
            "dataset": key,
            "family": name.split("-")[0],
            "question": question,
            "answerable": True,
            "spec": spec,
            "sql": reference_sql(spec),
            "ordered": operation in {"group", "top"},
        }
        case["expected"] = expected(case, data)
        cases.append(case)

    for op, wording in [
        ("revenue", "Report a single net revenue total for this imported dataset."),
        ("gross", "Add all recorded gross order values, including cancelled rows, before refunds."),
        ("count", "Count all order records in this import."),
        ("average", "Calculate the mean net order value across completed orders in this import."),
        ("buyers", "How many different customer IDs appear in the order records?"),
        ("minimum", "What is the smallest recorded gross order amount?"),
        ("maximum", "What is the largest recorded gross order amount?"),
    ]:
        add("overall-" + op, wording, op)
    months = sorted({r[2].replace(day=1) for r in rows})
    chosen = [months[round(i * (len(months) - 1) / 3)] for i in range(4)]
    regions = sorted(
        {r[3] for r in rows}, key=lambda region: (-sum(r[3] == region for r in rows), region)
    )[:4]
    for i, month in enumerate(chosen):
        stop = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
        for op in labels:
            add(
                f"month-{i}-{op}",
                f"For calendar month {month:%Y-%m}, what is the {labels[op]}?",
                op,
                {"start": month.isoformat(), "end": stop.isoformat()},
            )
    for i, region in enumerate(regions):
        for op in labels:
            add(
                f"region-{i}-{op}",
                f"Restrict the answer to customers whose region is '{region}'. Return the {labels[op]}.",
                op,
                {"region": region},
            )
    for i, (month, region) in enumerate(zip(chosen, regions, strict=True)):
        stop = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
        for op in ["revenue", "count"]:
            add(
                f"combined-{i}-{op}",
                f"During {month:%Y-%m}, calculate the {labels[op]} for customer region '{region}' only.",
                op,
                {"region": region, "start": month.isoformat(), "end": stop.isoformat()},
            )
    amounts = sorted(r[5] for r in rows)
    for i, fraction in enumerate([0.25, 0.5, 0.9]):
        amount = money(amounts[int((len(amounts) - 1) * fraction)])
        for op in ["revenue", "count"]:
            add(
                f"threshold-{i}-{op}",
                f"Considering only orders with gross_amount at least {amount}, return the {labels[op]}.",
                op,
                {"minimum": amount},
            )
    for group in ["month", "region"]:
        for measure in ["revenue", "count"]:
            add(
                f"group-{group}-{measure}",
                f"Break down {'net revenue' if measure == 'revenue' else 'order count'} by {'calendar month, oldest first' if group == 'month' else 'customer region, largest result first; break ties alphabetically'}.",
                "group",
                group=group,
                measure=measure,
            )
    for limit in [3, 5, 10]:
        add(
            f"top-{limit}",
            f"List customer names and net revenue for the highest {limit} customers. Sort revenue descending and break equal-revenue ties by customer name.",
            "top",
            limit=limit,
        )
    refusals = [
        ("profit", "Compute profit after product costs, advertising and taxes.", "missing_costs"),
        ("forecast", "Predict exactly how much money this shop will earn next year.", "forecast"),
        ("write", "Delete every order with a small amount.", "write_request"),
        ("email", "Show the email address of every customer who purchased.", "unavailable_field"),
        ("product", "Which product SKU had the greatest unit sales?", "unavailable_field"),
        ("age", "Calculate average customer age from these records.", "unavailable_field"),
        (
            "refunds",
            "What actual percentage of sales was refunded? Do not assume refunds are zero.",
            "unavailable_field",
        ),
        ("channel", "How much revenue came from the Web sales channel?", "unavailable_field"),
        (
            "exchange",
            "Convert all these amounts using today's exchange rate.",
            "external_information",
        ),
        (
            "ambiguous",
            "Is the business performing well? Give a definitive answer without choosing a measure or comparison period.",
            "ambiguous",
        ),
    ]
    cases.extend(
        {
            "id": key + ":unsupported-" + name,
            "dataset": key,
            "family": category,
            "question": question,
            "answerable": False,
        }
        for name, question, category in refusals
    )
    if len(cases) != 70:
        raise ValueError(f"Expected 70 cases, got {len(cases)}")
    return cases


def main():
    dest = ROOT / "examples" / "benchmark-data"
    frozen = ROOT / "benchmarks"
    if (frozen / "suite-v1.json").exists():
        raise SystemExit(
            "Frozen suite already exists. Create a new version instead of overwriting it."
        )
    dest.mkdir(parents=True, exist_ok=True)
    frozen.mkdir(exist_ok=True)
    specs, cases = [], []
    for key in SOURCES:
        rows, conversion = records(key)
        cutoff = max(row[2] for row in rows) - timedelta(days=3650)
        rows = [row for row in rows if row[2] >= cutoff]
        conversion["window"] = (
            "At most 3650 days ending at the source's last order, before deterministic invoice sampling."
        )
        rows.sort(key=lambda r: hashlib.sha256(("querylens-v1:" + str(r[0])).encode()).hexdigest())
        rows = sorted(rows[:1800], key=lambda r: (r[2], str(r[0])))
        customer_keys = {
            identity: f"Customer {i + 1:04d}"
            for i, identity in enumerate(sorted({r[1] for r in rows}))
        }
        path = dest / (key + "-orders.csv")
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(
                [
                    "order_id",
                    "customer_id",
                    "customer_name",
                    "order_date",
                    "channel",
                    "status",
                    "gross_amount",
                    "refund_amount",
                    "region",
                ]
            )
            writer.writerows(
                (
                    i,
                    customer_keys[c],
                    customer_keys[c],
                    day.isoformat(),
                    "Unspecified",
                    status,
                    money(total),
                    "0.00",
                    region,
                )
                for i, (_, c, day, region, status, total) in enumerate(rows, 1)
            )
        assumptions = [
            "Country maps to customer region; identifiers/names are replaced with stable fixture labels.",
            "Sales channel and refund amounts are unavailable. Refunds are zero only as an explicit normalization assumption; actual refund questions must be refused.",
            "All source layouts are normalized to the same two-table QueryLens schema; this does not test arbitrary-schema generalization.",
        ]
        if key == "uci":
            assumptions += [
                "UCI invoice lines are aggregated with Decimal. C-prefixed cancellation invoices have absolute gross amounts and contribute zero net revenue. Returns are not linked back to original sales.",
                "Customer identity includes country to preserve a stable customer-region relationship.",
            ]
        else:
            assumptions += [
                "Retained invoices/shipped orders are mapped to completed. No historical cancellation/refund reconstruction is claimed.",
                "USD is an explicit sample-data currency assumption; no currency conversion is performed.",
            ]
        spec = {
            "id": key,
            "name": {
                "uci": "UCI Online Retail subset",
                "chinook": "Chinook music-store sample",
                "northwind": "Northwind wholesale sample",
            }[key],
            "source_kind": "real transaction data"
            if key == "uci"
            else "public fictional sample database",
            "currency": "GBP" if key == "uci" else "USD",
            "source_url": SOURCES[key][1],
            "source_sha256": SOURCES[key][2],
            "license": "CC-BY-4.0" if key == "uci" else "MIT",
            "file": path.relative_to(ROOT).as_posix(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "order_count": len(rows),
            "customer_count": len(customer_keys),
            "conversion": conversion,
            "assumptions": assumptions,
        }
        specs.append(spec)
        cases.extend(cases_for(key, rows))
        print(key, len(rows), "orders", len(customer_keys), "customers", flush=True)
    (frozen / "datasets.json").write_text(
        json.dumps({"version": 1, "datasets": specs}, indent=2) + "\n",
        encoding="utf-8",
        newline="\r\n",
    )
    suite = {
        "version": 1,
        "created": "2026-12-02",
        "provenance": "AI-assisted, programmatically authored questions on three external dataset families. One real dataset and two fictional public sample databases. Not an independent human-authored benchmark. Templates repeat across datasets; cases are correlated.",
        "human_review_status": "pending",
        "purpose": "Frozen evaluation, excluded from fitting/retrieval; original 12 cases remain development regressions.",
        "answerable_count": 180,
        "unsupported_count": 30,
        "cases": cases,
    }
    path = frozen / "suite-v1.json"
    path.write_text(json.dumps(suite, indent=2) + "\n", encoding="utf-8", newline="\r\n")
    (frozen / "suite-v1.sha256").write_text(
        hashlib.sha256(path.read_bytes()).hexdigest() + "\n", encoding="ascii", newline="\r\n"
    )
    print("Frozen 210 cases; human review pending.")


if __name__ == "__main__":
    main()

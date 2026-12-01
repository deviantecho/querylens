"""Read frozen order fixtures. The original source schemas are not queried by the model."""

import csv
import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_suite(root=ROOT):
    path = Path(root) / "benchmarks" / "suite-v1.json"
    suite = json.loads(path.read_text(encoding="utf-8"))
    checksum = (Path(root) / "benchmarks" / "suite-v1.sha256").read_text().strip()
    if digest(path) != checksum:
        raise ValueError("Frozen suite checksum mismatch")
    manifest = json.loads((Path(root) / "benchmarks" / "datasets.json").read_text())
    for spec in manifest["datasets"]:
        if digest(Path(root) / spec["file"]) != spec["sha256"]:
            raise ValueError(f"Frozen dataset checksum mismatch: {spec['id']}")
    return suite, manifest, digest(path)


def read_orders(path):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        row["order_date"] = date.fromisoformat(row["order_date"])
        row["gross_amount"] = Decimal(row["gross_amount"])
        row["refund_amount"] = Decimal(row["refund_amount"])
        row["net_revenue"] = (
            row["gross_amount"] - row["refund_amount"]
            if row["status"] == "completed"
            else Decimal(0)
        )
    return rows


def write_warehouse(rows, path):
    from querylens.dataset import write_dataset

    keys = sorted({r["customer_id"] for r in rows})
    ids = {key: i + 1 for i, key in enumerate(keys)}
    details = {r["customer_id"]: r for r in rows}
    customers = [
        (ids[k], details[k]["customer_name"], details[k]["region"], "Unspecified") for k in keys
    ]
    orders = [
        (
            i + 1,
            ids[r["customer_id"]],
            r["order_date"],
            r["channel"],
            r["status"],
            float(r["gross_amount"]),
            float(r["refund_amount"]),
        )
        for i, r in enumerate(rows)
    ]
    write_dataset(path, customers, orders)


def dataset_info(spec, rows):
    return {
        "id": "benchmark-v1-" + spec["id"],
        "kind": "upload",
        "shop_name": spec["name"],
        "currency": spec["currency"],
        "start": min(r["order_date"] for r in rows).isoformat(),
        "end": max(r["order_date"] for r in rows).isoformat(),
        "order_count": len(rows),
        "customer_count": len({r["customer_id"] for r in rows}),
        "channels": sorted({r["channel"] for r in rows}),
        "regions": sorted({r["region"] for r in rows}),
        "unavailable_fields": ["channel", "refund_amount", "segment"],
        "warnings": spec["assumptions"],
    }

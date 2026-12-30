import duckdb
import pytest

from querylens.dataset import create_dataset, write_dataset


def _counts(path):
    with duckdb.connect(str(path), read_only=True) as db:
        customers = db.execute("SELECT COUNT(*) FROM raw_customers").fetchone()[0]
        orders = db.execute("SELECT COUNT(*) FROM raw_orders").fetchone()[0]
        regions = db.execute(
            "SELECT region, COUNT(*) FROM raw_customers GROUP BY region ORDER BY region"
        ).fetchall()
    return customers, orders, regions


def test_create_dataset_builds_balanced_demo_warehouse(tmp_path):
    path = tmp_path / "warehouse.duckdb"
    create_dataset(path)

    customers, orders, regions = _counts(path)
    assert customers == 48
    # 120 + 12 * month orders for each month of 2025.
    assert orders == 2376
    assert regions == [("East", 12), ("North", 12), ("South", 12), ("West", 12)]


def test_create_dataset_orders_stay_inside_the_modeled_domain(tmp_path):
    path = tmp_path / "warehouse.duckdb"
    create_dataset(path)

    with duckdb.connect(str(path), read_only=True) as db:
        earliest, latest = db.execute(
            "SELECT MIN(order_date), MAX(order_date) FROM raw_orders"
        ).fetchone()
        channels = {
            row[0] for row in db.execute("SELECT DISTINCT channel FROM raw_orders").fetchall()
        }
        statuses = {
            row[0] for row in db.execute("SELECT DISTINCT status FROM raw_orders").fetchall()
        }
        refunded_cancelled = db.execute(
            "SELECT COUNT(*) FROM raw_orders WHERE refund_amount > 0 AND status != 'completed'"
        ).fetchone()[0]
        orphan_orders = db.execute(
            "SELECT COUNT(*) FROM raw_orders o LEFT JOIN raw_customers c "
            "ON o.customer_id = c.customer_id WHERE c.customer_id IS NULL"
        ).fetchone()[0]

    assert earliest.year == latest.year == 2025
    assert channels == {"Mobile", "Partner", "Web"}
    assert statuses == {"cancelled", "completed"}
    assert refunded_cancelled == 0
    assert orphan_orders == 0


def test_create_dataset_is_deterministic_and_idempotent(tmp_path):
    first = tmp_path / "first.duckdb"
    second = tmp_path / "second.duckdb"
    create_dataset(first)
    create_dataset(second)

    def totals(path):
        with duckdb.connect(str(path), read_only=True) as db:
            return db.execute(
                "SELECT COUNT(*), ROUND(SUM(gross_amount), 2), ROUND(SUM(refund_amount), 2) "
                "FROM raw_orders"
            ).fetchone()

    assert totals(first) == totals(second)

    size_before = first.stat().st_size
    create_dataset(first)
    assert first.stat().st_size == size_before
    assert _counts(first) == _counts(second)


def test_failed_write_leaves_no_partial_warehouse(tmp_path):
    path = tmp_path / "warehouse.duckdb"
    duplicate_customers = [
        (1, "Avery Shah", "North", "Consumer"),
        (1, "Riley Chen", "South", "Consumer"),
    ]
    with pytest.raises(duckdb.ConstraintException):
        write_dataset(path, duplicate_customers, [])
    # Callers treat an existing file as ready, so a failed write must not
    # leave one behind, and must not litter the directory either.
    assert not path.exists()
    assert list(tmp_path.iterdir()) == []
    # A later attempt with valid records still succeeds.
    create_dataset(path)
    assert _counts(path)[0] == 48


def test_write_dataset_refuses_to_overwrite_existing_warehouse(tmp_path):
    path = tmp_path / "warehouse.duckdb"
    create_dataset(path)
    size_before = path.stat().st_size
    with pytest.raises(FileExistsError):
        write_dataset(path, [(1, "Avery Shah", "North", "Consumer")], [])
    assert path.stat().st_size == size_before
    assert _counts(path)[0] == 48

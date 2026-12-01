from datetime import date
from types import SimpleNamespace

import pytest

from querylens.ai.semantics import SemanticGuardError, preflight, validate_constraints
from querylens.dataset import write_dataset
from querylens.errors import QueryError
from querylens.service import Workbench


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT SUM(net_revenue)/SUM(CASE WHEN channel='Partner' AND status='completed' THEN 1 ELSE 0 END) FROM orders",
        "SELECT AVG(net_revenue) FROM orders WHERE channel='Partner' OR 1=1",
        "SELECT 'Partner', AVG(net_revenue) FROM orders WHERE status='completed'",
    ],
)
def test_channel_constraint_cannot_be_satisfied_by_a_conditional_denominator_or_literal(sql):
    with pytest.raises(SemanticGuardError, match="channel"):
        validate_constraints("Average net order value for Partner orders", sql)


def test_region_filter_requires_the_customer_relation_and_completed_average():
    validate_constraints(
        "Average order value in North",
        "SELECT AVG(o.net_revenue) FROM orders o JOIN customers c ON o.customer_id=c.customer_id WHERE c.region='North' AND o.status='completed'",
    )
    with pytest.raises(SemanticGuardError, match="completed"):
        validate_constraints(
            "Average order value in North",
            "SELECT AVG(o.net_revenue) FROM orders o JOIN customers c ON o.customer_id=c.customer_id WHERE c.region='North'",
        )


def test_multichannel_comparison_is_not_mistaken_for_a_single_channel_filter():
    validate_constraints(
        "Compare Web, Mobile and Partner revenue",
        "SELECT channel,SUM(net_revenue) FROM orders GROUP BY channel",
    )


def test_missing_fields_are_rejected_without_banning_gross_before_refunds():
    info = {"unavailable_fields": ["channel", "refund_amount"]}
    with pytest.raises(SemanticGuardError, match="channel"):
        preflight("Revenue from the Web channel", info)
    with pytest.raises(SemanticGuardError, match="refund_amount"):
        preflight("What actual percentage was refunded?", info)
    preflight("Gross recorded value before refunds", info)


def fixture_workbench(tmp_path, sqls):
    write_dataset(
        tmp_path / "commerce.duckdb",
        [(1, "One", "North", "Consumer")],
        [
            (1, 1, date(2025, 1, 1), "Partner", "completed", 100.0, 10.0),
            (2, 1, date(2025, 1, 2), "Partner", "completed", 30.0, 0.0),
            (3, 1, date(2025, 1, 3), "Web", "completed", 999999.0, 0.0),
            (4, 1, date(2025, 1, 4), "Partner", "cancelled", 500.0, 0.0),
        ],
    )
    calls = []

    def draft(question, backend, retrieval, repair=None):
        calls.append(repair)
        return {
            "sql": sqls[min(len(calls) - 1, len(sqls) - 1)],
            "source": "Test adapter",
            "explanation": "Stubbed model output",
            "context": [],
            "trace": {"backend": "local"},
        }

    ai = SimpleNamespace(retriever=SimpleNamespace(search=lambda q: []), draft=draft)
    return Workbench(tmp_path, seed=False, ai=ai), calls


def test_semantic_failure_repairs_once_before_a_reviewable_plan_is_saved(tmp_path):
    bad = "SELECT SUM(net_revenue)/SUM(CASE WHEN channel='Partner' AND status='completed' THEN 1 ELSE 0 END) FROM orders"
    good = "SELECT AVG(net_revenue) FROM orders WHERE channel='Partner' AND status='completed'"
    workbench, calls = fixture_workbench(tmp_path, [bad, good])
    plan = workbench.plan("Average net order value for completed Partner orders", backend="local")
    assert len(calls) == 2
    assert "channel" in calls[1]["error"]
    assert plan["ai_trace"]["repair_invoked"]
    assert workbench.execute(plan["id"])["rows"] == [[60.0]]
    # The large unrelated Web order and cancelled Partner order must not enter this average.


def test_failed_second_draft_is_not_saved_and_retains_repair_evidence(tmp_path):
    workbench, calls = fixture_workbench(tmp_path, ["SELECT AVG(net_revenue) FROM orders"])
    with pytest.raises(QueryError) as caught:
        workbench.plan("Average net order value for Partner orders", backend="local")
    assert len(calls) == 2
    assert caught.value.ai_trace["repair_invoked"]
    assert len(caught.value.ai_trace["attempts"]) == 2
    with workbench._history() as db:
        assert db.execute("SELECT COUNT(*) FROM plans").fetchone()[0] == 0


def test_no_repair_branch_keeps_the_original_error(tmp_path):
    workbench, calls = fixture_workbench(tmp_path, ["SELECT AVG(net_revenue) FROM orders"])
    with pytest.raises(SemanticGuardError):
        workbench.plan("Average net order value for Partner orders", backend="local", repair=False)
    assert len(calls) == 1


def test_missing_customer_join_is_repaired_before_a_regional_count_runs(tmp_path):
    bad = "SELECT COUNT(*) FROM orders WHERE customers.region='North' AND status='completed'"
    good = "SELECT COUNT(*) FROM orders o JOIN customers c ON o.customer_id=c.customer_id WHERE c.region='North' AND o.status='completed'"
    workbench, calls = fixture_workbench(tmp_path, [bad, good])
    plan = workbench.plan("Count completed orders placed by customers in North", backend="local")
    assert len(calls) == 2
    assert "not found" in calls[1]["error"]
    assert workbench.execute(plan["id"])["rows"] == [[3]]


def test_paired_benchmark_reuses_the_first_draft_and_only_regenerates_for_repair(tmp_path):
    from querylens.benchmarks.runner import evaluate_branch

    good = "SELECT AVG(net_revenue) FROM orders WHERE channel='Partner' AND status='completed'"
    workbench, calls = fixture_workbench(tmp_path, [good])
    draft = {
        "sql": "SELECT AVG(net_revenue) FROM orders",
        "source": "Synthetic test adapter",
        "explanation": "First draft",
        "context": [],
        "trace": {"backend": "local"},
    }
    case = {
        "question": "Average net order value for Partner orders",
        "answerable": True,
        "expected": [[60.0]],
        "ordered": False,
    }
    baseline = evaluate_branch(workbench, case, draft, None, 10, True, False)
    repaired = evaluate_branch(workbench, case, draft, None, 10, True, True)
    assert not baseline["execution_correct"] and baseline["pipeline_rejected"]
    assert repaired["execution_correct"] and repaired["repair_invoked"]
    assert len(calls) == 1  # Only the repair called the adapter; both branches reused draft.
    assert baseline["first_draft_ms"] == repaired["first_draft_ms"] == 10
    assert "attempts" not in draft["trace"]

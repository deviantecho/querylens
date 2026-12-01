import json

import pytest

from querylens.ai.intent import rows
from querylens.benchmarks.data import ROOT, load_suite, read_orders
from querylens.benchmarks.oracle import expected
from querylens.benchmarks.runner import distribution, peak_rss_mb
from querylens.catalog import normalize


def test_frozen_suite_counts_provenance_and_exact_split_exclusion():
    suite, manifest, checksum = load_suite()
    assert len(checksum) == 64
    assert len(suite["cases"]) == 210
    assert sum(c["answerable"] for c in suite["cases"]) == 180
    assert len(manifest["datasets"]) == 3
    assert suite["human_review_status"] == "pending"
    known = {normalize(q) for split in ["train", "dev", "test"] for q, _ in rows(split)}
    assert not known.intersection(normalize(c["question"]) for c in suite["cases"])


def test_all_frozen_answers_are_derived_from_independent_decimal_oracles():
    suite, manifest, _ = load_suite()
    data = {spec["id"]: read_orders(ROOT / spec["file"]) for spec in manifest["datasets"]}
    for case in suite["cases"]:
        if case["answerable"]:
            assert expected(case, data[case["dataset"]]) == case["expected"]


def test_corrupted_suite_is_rejected(tmp_path):
    (tmp_path / "benchmarks").mkdir()
    (tmp_path / "benchmarks" / "suite-v1.json").write_text(json.dumps({"changed": True}))
    (tmp_path / "benchmarks" / "suite-v1.sha256").write_text("0" * 64)
    with pytest.raises(ValueError, match="checksum"):
        load_suite(tmp_path)


def test_latency_percentiles_and_memory_are_actual_measurements():
    assert distribution([10, 20, 30, 40])["p50"] == 25
    assert distribution([10, 20, 30, 40])["p95"] == 38.5
    assert distribution([])["p95"] is None
    assert peak_rss_mb() > 0

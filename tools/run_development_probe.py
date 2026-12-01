"""Measure current TF-IDF retrieval/repair on the known twelve development cases."""

import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from querylens.ai.evaluate import benchmark  # noqa: E402
from querylens.benchmarks.runner import (  # noqa: E402
    VARIANTS,
    code_hash,
    distribution,
    evaluate_branch,
    peak_rss_mb,
)
from querylens.errors import QueryError  # noqa: E402
from querylens.model_download import FILENAME  # noqa: E402
from querylens.service import Workbench  # noqa: E402


def main():
    directory = ROOT / ".querylens" / "development-probe-v05"
    directory.mkdir(exist_ok=True)
    if (directory / "report.json").exists():
        raise SystemExit("Development probe already recorded; retain it or choose a new version.")
    os.environ["QUERYLENS_GGUF"] = str(ROOT / ".querylens" / "models" / FILENAME)
    # Reuse the freshly seeded demo base, not its separately stored uploaded shop.
    source = ROOT / ".querylens" / "demo-review" / "commerce.duckdb"
    if source.exists() and not (directory / "commerce.duckdb").exists():
        shutil.copyfile(source, directory / "commerce.duckdb")
    workbench = Workbench(directory)
    dataset = benchmark()
    cases = []
    for case in dataset["cases"]:
        reference = workbench._run(workbench._compile(case["sql"]).executable_sql)
        cases.append({**case, "answerable": True, "expected": reference["rows"]})
    records = []
    for case in cases:
        predictions = []
        for retrieval in [False, True]:
            started = time.perf_counter()
            answer, draft_error = None, None
            try:
                answer = workbench.ai.draft(case["question"], "local", retrieval)
            except QueryError as error:
                draft_error = str(error)
            elapsed = (time.perf_counter() - started) * 1000
            for repair in [False, True]:
                predictions.append(
                    evaluate_branch(
                        workbench, case, answer, draft_error, elapsed, retrieval, repair
                    )
                )
        records.append(
            {
                "case_id": case["id"],
                "question": case["question"],
                "expected": case["expected"],
                "predictions": predictions,
            }
        )
        print(f"Development probe {len(records)}/12: {case['id']}", flush=True)
    variants = []
    for name in VARIANTS:
        results = [p for row in records for p in row["predictions"] if p["variant"] == name]
        variants.append(
            {
                "name": name,
                "correct": sum(r["execution_correct"] for r in results),
                "count": len(results),
                "repair_invoked": sum(r["repair_invoked"] for r in results),
                "warm_end_to_end_ms": distribution(
                    [r["end_to_end_ms"] for r in results if not r["cold_start"]]
                ),
            }
        )
    report = {
        "created": datetime.now(timezone.utc).isoformat(),
        "kind": "known development regressions, not a held-out test",
        "code_sha256": code_hash(),
        "retrieval": "Query-dependent TF-IDF schema/rule/training-example retrieval on the original synthetic warehouse; differs from the uploaded-data all-rules context ablation.",
        "paired_first_drafts": True,
        "model": FILENAME,
        "process_peak_rss_mb": peak_rss_mb(),
        "variants": variants,
        "cases": records,
    }
    path = directory / "report.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(variants, indent=2))


if __name__ == "__main__":
    main()

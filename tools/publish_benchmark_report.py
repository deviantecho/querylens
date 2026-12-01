"""Publish complete, provenance-matched local evidence into repository reports."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from querylens.ai.evaluate import same_result  # noqa: E402
from querylens.benchmarks.data import load_suite  # noqa: E402
from querylens.benchmarks.runner import VARIANTS, code_hash  # noqa: E402


def validate(report):
    suite, _, checksum = load_suite()
    if not report.get("complete") or report.get("completed_cases") != 210:
        raise ValueError("Only a complete 210-case result may replace public evidence")
    if report["metadata"]["suite_sha256"] != checksum:
        raise ValueError("Suite checksum mismatch")
    if report["metadata"]["code_sha256"] != code_hash():
        raise ValueError("Working source differs from the evaluated code")
    ids = [row["case_id"] for row in report["cases"]]
    if len(set(ids)) != 210 or set(ids) != {case["id"] for case in suite["cases"]}:
        raise ValueError("Missing, unknown or repeated case IDs")
    for row in report["cases"]:
        names = [p["variant"] for p in row["predictions"]]
        if len(names) != 4 or set(names) != set(VARIANTS):
            raise ValueError("Each case must retain all four paired conditions")
    summaries = [variant["name"] for variant in report["variants"]]
    if len(summaries) != 4 or set(summaries) != set(VARIANTS):
        raise ValueError("All four metric summaries are required")
    by_id = {case["id"]: case for case in suite["cases"]}
    for row in report["cases"]:
        case = by_id[row["case_id"]]
        if not case["answerable"]:
            continue
        for prediction in row["predictions"]:
            checked_correct = False
            if prediction["executed"]:
                target = {
                    "rows": case["expected"],
                    "columns": [None] * len(case["expected"][0]),
                    "truncated": False,
                }
                checked_correct = same_result(prediction["result"], target, case["ordered"])
            if checked_correct != prediction["execution_correct"]:
                raise ValueError(f"Saved correctness disagrees with frozen reference: {case['id']}")
    for variant in report["variants"]:
        if variant["answerable_count"] != 180 or variant["unsupported_count"] != 30:
            raise ValueError("Incorrect metric denominators")
        predictions = [
            (by_id[row["case_id"]], pred)
            for row in report["cases"]
            for pred in row["predictions"]
            if pred["variant"] == variant["name"]
        ]
        if variant["correct"] != sum(
            pred["execution_correct"] for case, pred in predictions if case["answerable"]
        ):
            raise ValueError("Summary numerator disagrees with case evidence")
        if variant["unsupported_rejected"] != sum(
            pred["pipeline_rejected"] for case, pred in predictions if not case["answerable"]
        ):
            raise ValueError("Unsupported summary disagrees with case evidence")


def markdown(report):
    rows = [
        "# Public-data local Qwen evaluation, version 1",
        "",
        "Completed CPU-local business-context/repair experiment on **180 answerable and 30 unsupported questions** across three normalized external dataset families. One source contains real transactions; two are fictional public sample databases. Questions are AI-assisted and templated; **independent human review is pending**. Internal condition names retain the API's retrieval flag; on this upload path it controls inclusion of all uploaded business rules, not a TF-IDF search over examples.",
        "",
        "| Condition | Correct / 180 | Unsupported rejected / 30 | Warm median | Warm p95 | Repairs invoked |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for variant in report["variants"]:
        timing = variant["warm_answerable_end_to_end_ms"]
        rows.append(
            f"| {variant['name']} | {variant['correct']}/180 ({variant['execution_accuracy']:.1%}) | {variant['unsupported_rejected']}/30 | {timing['p50'] / 1000:.2f} s | {timing['p95'] / 1000:.2f} s | {variant['repair_invoked']} |"
        )
    rows += [
        "",
        "## Results by dataset",
        "",
        "| Dataset | " + " | ".join(VARIANTS) + " |",
        "| --- | " + " | ".join("---" for _ in VARIANTS) + " |",
    ]
    for spec in report["datasets"]:
        rows.append(
            "| "
            + spec["name"]
            + " | "
            + " | ".join(
                f"{v['by_dataset'][spec['id']]['correct']}/{v['by_dataset'][spec['id']]['total']}"
                for v in report["variants"]
            )
            + " |"
        )
    rows += [
        "",
        "## Failure analysis",
        "",
        "Counts below cover all four paired conditions; they are condition-level outcomes, not independent questions.",
        "",
        "| Outcome among answerable cases | Count |",
        "| --- | --- |",
    ]
    cases = {c["id"]: c for c in load_suite()[0]["cases"]}
    errors = Counter()
    for row in report["cases"]:
        if cases[row["case_id"]]["answerable"]:
            for prediction in row["predictions"]:
                if prediction["execution_correct"]:
                    continue
                errors[
                    "Executed; results differ from the reference contract"
                    if prediction["executed"]
                    else prediction.get("error_type", "Unknown error")
                ] += 1
    rows.extend(f"| {name} | {count} |" for name, count in errors.most_common())
    metadata = report["metadata"]
    rows += [
        "",
        "## Measurement conditions",
        "",
        f"- Question diversity: {report['question_diversity']['dataset_question_cases']} dataset/question cases, {report['question_diversity']['unique_question_texts']} distinct question texts and {report['question_diversity']['template_signatures']} template signatures. These are not 210 independent human questions.",
        f"- CPU: {metadata['cpu']}; {metadata['inference_threads']} inference threads; no GPU layers.",
        f"- Process lifetime peak resident memory: **{report['process_peak_rss_mb']:,.2f} MiB**. This includes Python, classifier, model and report overhead, not just model weights.",
        f"- Model: `{metadata['model_file']}`; SHA-256 `{metadata['model_sha256']}`.",
        f"- Frozen suite SHA-256: `{metadata['suite_sha256']}`.",
        f"- Evaluated working-source SHA-256: `{metadata['code_sha256']}`. Source commit at launch: `{metadata['git_commit']}`; the working-source hash includes the uncommitted implementation actually evaluated.",
        "- Repair/no-repair conditions share each first draft. Latency is measured draft time plus measured branch work; these are paired branches, not four independent runs.",
        "- Warm latency excludes the initial model-loading draft, includes failed answerable cases and measures unsupported requests separately. This is a sequential desktop run, not a load test.",
        "- Unsupported rejection includes deterministic preflight/SQL/semantic checks; it is not a pure LLM-refusal score.",
        "- Templating creates correlated cases. Wilson intervals in JSON are descriptive, not proof of statistical significance.",
        "- Source schemas are normalized to the existing two-table QueryLens model. The result does not establish arbitrary-schema or production accuracy.",
        "",
        "The full queries, outputs, errors, timings, versions and case IDs are retained in [benchmark-v1.json](benchmark-v1.json). Reproduction and dataset limitations are in [the evaluation guide](../benchmarks/README.md). The original 12-question experiment remains separate historical evidence.",
        "",
    ]
    return "\n".join(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", type=Path)
    args = parser.parse_args()
    report = json.loads((args.run_directory / "report.json").read_text(encoding="utf-8"))
    validate(report)
    suite = load_suite()[0]
    signatures = set()
    for case in suite["cases"]:
        if not case["answerable"]:
            signatures.add(("unsupported", case["id"].split(":", 1)[1]))
        else:
            spec = case["spec"]
            signatures.add(
                (case["family"], spec["operation"], spec.get("group"), spec.get("measure"))
            )
    report["question_diversity"] = {
        "dataset_question_cases": len(suite["cases"]),
        "unique_question_texts": len({case["question"] for case in suite["cases"]}),
        "template_signatures": len(signatures),
        "note": "Case count is not the number of independent human-written questions. Language templates and some exact question texts repeat across datasets.",
    }
    target = ROOT / "reports"
    target.mkdir(exist_ok=True)
    (target / "benchmark-v1.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary = {key: value for key, value in report.items() if key != "cases"}
    (target / "benchmark-v1-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    (target / "BENCHMARK_V1.md").write_text(markdown(report), encoding="utf-8")
    print("Published complete report, compact application summary and readable results.")


if __name__ == "__main__":
    main()

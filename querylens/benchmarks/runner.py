"""Paired local retrieval/repair ablation with resumable, case-level evidence."""

import hashlib
import importlib.metadata
import json
import os
import platform
import random
import statistics
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from querylens.ai.evaluate import same_result, wilson
from querylens.ai.semantics import preflight
from querylens.benchmarks.data import ROOT, dataset_info, load_suite, read_orders, write_warehouse
from querylens.benchmarks.oracle import expected
from querylens.errors import QueryError
from querylens.service import Workbench

VARIANTS = (
    "no_retrieval_no_repair",
    "no_retrieval_repair",
    "retrieval_no_repair",
    "retrieval_repair",
)


def peak_rss_mb():
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (name, ctypes.c_size_t)
                for name in [
                    "PeakWorkingSetSize",
                    "WorkingSetSize",
                    "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage",
                    "PagefileUsage",
                    "PeakPagefileUsage",
                ]
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(Counters),
            wintypes.DWORD,
        ]
        if not psapi.GetProcessMemoryInfo(
            kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb
        ):
            raise OSError(ctypes.get_last_error(), "Cannot measure process peak memory")
        return round(counters.PeakWorkingSetSize / 2**20, 2)
    import resource

    return round(
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        / (2**20 if platform.system() == "Darwin" else 1024),
        2,
    )


def cpu_name():
    if os.name == "nt":
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        ) as key:
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    return platform.processor() or platform.machine()


def file_hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def code_hash():
    digest = hashlib.sha256()
    for path in sorted((ROOT / "querylens").rglob("*.py")):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    digest.update((ROOT / "querylens" / "models.json").read_bytes())
    return digest.hexdigest()


def distribution(values):
    if not values:
        return {"count": 0, "mean": None, "p50": None, "p95": None}
    ordered = sorted(values)

    def percentile(fraction):
        position = (len(ordered) - 1) * fraction
        low = int(position)
        return ordered[low] + (ordered[min(low + 1, len(ordered) - 1)] - ordered[low]) * (
            position - low
        )

    return {
        "count": len(values),
        "mean": round(statistics.mean(values), 2),
        "p50": round(percentile(0.5), 2),
        "p95": round(percentile(0.95), 2),
    }


def verify(root=ROOT):
    suite, manifest, checksum = load_suite(root)
    checked = 0
    with tempfile.TemporaryDirectory(prefix="querylens-oracles-") as directory:
        for spec in manifest["datasets"]:
            rows = read_orders(Path(root) / spec["file"])
            data_dir = Path(directory) / spec["id"]
            data_dir.mkdir()
            write_warehouse(rows, data_dir / "commerce.duckdb")
            workbench = Workbench(
                data_dir, seed=False, ai=object(), dataset_info=dataset_info(spec, rows)
            )
            for case in suite["cases"]:
                if case["dataset"] != spec["id"] or not case["answerable"]:
                    continue
                oracle = expected(case, rows)
                actual = workbench._run(workbench._compile(case["sql"]).executable_sql)
                target = {"rows": oracle, "columns": actual["columns"], "truncated": False}
                if oracle != case["expected"] or not same_result(actual, target, case["ordered"]):
                    raise ValueError(f"Independent oracle/reference disagreement: {case['id']}")
                checked += 1
    return {
        "suite_sha256": checksum,
        "verified_answers": checked,
        "unsupported_cases": sum(not c["answerable"] for c in suite["cases"]),
        "human_review_status": suite["human_review_status"],
    }


def evaluate_branch(workbench, case, draft, draft_error, draft_ms, retrieval, repair):
    start = time.perf_counter()
    record = {
        "variant": ("retrieval" if retrieval else "no_retrieval")
        + ("_repair" if repair else "_no_repair"),
        "accepted": False,
        "executed": False,
        "execution_correct": False,
        "pipeline_rejected": False,
        "first_draft_ms": round(draft_ms, 2),
        "cold_start": bool((draft or {}).get("trace", {}).get("cold_start")),
        "first_draft_trace": (draft or {}).get("trace", {}),
    }
    try:
        if draft_error:
            raise QueryError(draft_error)
        plan = workbench.plan(
            case["question"], backend="local", retrieval=retrieval, repair=repair, _draft=draft
        )
        record.update(accepted=True, sql=plan["sql"], trace=plan["ai_trace"])
        actual = workbench._run(plan["planned_sql"])
        record.update(executed=True, result=actual)
        if case["answerable"]:
            record["execution_correct"] = same_result(
                actual,
                {
                    "rows": case["expected"],
                    "columns": [None]
                    * (len(case["expected"][0]) if case["expected"] else len(actual["columns"])),
                    "truncated": False,
                },
                case["ordered"],
            )
    except (QueryError, duckdb.Error) as error:
        record.update(
            error=str(error),
            error_type=type(error).__name__,
            pipeline_rejected=not record["accepted"],
        )
        if hasattr(error, "ai_trace"):
            record["trace"] = error.ai_trace
    branch_ms = (time.perf_counter() - start) * 1000
    record["branch_ms"] = round(branch_ms, 2)
    record["end_to_end_ms"] = round(draft_ms + branch_ms, 2)
    record["repair_invoked"] = bool(record.get("trace", {}).get("repair_invoked"))
    return record


def summarize(rows, suite, manifest, metadata):
    cases = {c["id"]: c for c in suite["cases"]}
    variants = []
    for name in VARIANTS:
        predictions = [
            (cases[row["case_id"]], prediction)
            for row in rows
            for prediction in row["predictions"]
            if prediction["variant"] == name
        ]
        answerable = [(c, p) for c, p in predictions if c["answerable"]]
        unsupported = [(c, p) for c, p in predictions if not c["answerable"]]
        correct = sum(p["execution_correct"] for _, p in answerable)
        rejected = sum(p["pipeline_rejected"] for _, p in unsupported)

        def breakdown(key):
            result = {}
            for category in sorted({c[key] for c, _ in answerable}):
                group = [p for c, p in answerable if c[key] == category]
                result[category] = {
                    "correct": sum(p["execution_correct"] for p in group),
                    "total": len(group),
                }
            return result

        variants.append(
            {
                "name": name,
                "correct": correct,
                "answerable_count": len(answerable),
                "execution_accuracy": round(correct / len(answerable), 4) if answerable else None,
                "descriptive_95pct_wilson": wilson(correct, len(answerable)),
                "accepted_answerable": sum(p["accepted"] for _, p in answerable),
                "unsupported_rejected": rejected,
                "unsupported_count": len(unsupported),
                "unsupported_rejection_rate": round(rejected / len(unsupported), 4)
                if unsupported
                else None,
                "repair_invoked": sum(p["repair_invoked"] for _, p in predictions),
                "warm_answerable_end_to_end_ms": distribution(
                    [p["end_to_end_ms"] for _, p in answerable if not p["cold_start"]]
                ),
                "unsupported_end_to_end_ms": distribution(
                    [p["end_to_end_ms"] for _, p in unsupported]
                ),
                "by_dataset": breakdown("dataset"),
                "by_family": breakdown("family"),
            }
        )
    return {
        "metadata": metadata,
        "completed_cases": len(rows),
        "expected_cases": len(suite["cases"]),
        "complete": len(rows) == len(suite["cases"]),
        "human_review_status": suite["human_review_status"],
        "limitations": [
            suite["provenance"],
            "Two retrieval conditions each generate one first draft; repair/no-repair branches share that draft. Branch latency is measured draft time plus measured validation/repair/execution time. These are paired counterfactual branches, not four independent model runs.",
            "Warm latency excludes the first model-loading draft; failures remain in the latency denominator. Unsupported latency is separate and can include pre-inference rejection.",
            "Memory is the process lifetime peak resident working set, including Python, classifier and local model; it is not per-variant or GPU memory.",
            "Wilson intervals are descriptive only: question templates repeat across datasets, so cases are correlated. No claim of independent human review, production accuracy, arbitrary-schema support, real users or business ROI.",
        ],
        "datasets": manifest["datasets"],
        "variants": variants,
        "process_peak_rss_mb": max([peak_rss_mb()] + [r["process_peak_rss_mb"] for r in rows]),
        "cases": rows,
    }


def run(output, model_path, resume=False, max_cases=None):
    suite, manifest, checksum = load_suite()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    os.environ["QUERYLENS_GGUF"] = str(Path(model_path).resolve())
    if not Path(model_path).is_file():
        raise ValueError("Install the local GGUF model before running the benchmark")
    metadata = {
        "suite_sha256": checksum,
        "code_sha256": code_hash(),
        "model_sha256": file_hash(model_path),
        "model_file": Path(model_path).name,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu": cpu_name(),
        "logical_cpus": os.cpu_count(),
        "gpu_layers": 0,
        "inference_threads": min(8, os.cpu_count() or 4),
        "context_tokens": 4096,
        "max_output_tokens": 384,
        "temperature": 0,
        "seed": 42,
        "versions": {
            name: importlib.metadata.version(name)
            for name in ["duckdb", "sqlglot", "scikit-learn", "llama-cpp-python"]
        },
        "started": datetime.now(timezone.utc).isoformat(),
        "git_commit": subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip(),
    }
    meta_path, checkpoint = output / "metadata.json", output / "cases.jsonl"
    records = []
    if meta_path.exists():
        if not resume:
            raise ValueError("Output already exists; choose a new directory or pass --resume")
        previous = json.loads(meta_path.read_text())
        for key in ["suite_sha256", "code_sha256", "model_sha256", "versions"]:
            if previous[key] != metadata[key]:
                raise ValueError(f"Resume provenance mismatch: {key}")
        metadata = previous
        for line in checkpoint.read_text().splitlines() if checkpoint.exists() else []:
            records.append(json.loads(line))
        if len({r["case_id"] for r in records}) != len(records):
            raise ValueError("Duplicate checkpoint case IDs")
    else:
        meta_path.write_text(json.dumps(metadata, indent=2) + "\n")
    done = {r["case_id"] for r in records}
    from querylens.ai.engine import AIEngine

    shared_dir = output / "engine"
    shared_dir.mkdir(exist_ok=True)
    engine = AIEngine(shared_dir)
    rng = random.Random(42)
    selected = suite["cases"][:max_cases] if max_cases else suite["cases"]
    selected_ids = {c["id"] for c in selected}
    with checkpoint.open("a", encoding="utf-8") as stream:
        for spec in manifest["datasets"]:
            data = read_orders(ROOT / spec["file"])
            directory = output / spec["id"]
            directory.mkdir(exist_ok=True)
            if not (directory / "commerce.duckdb").exists():
                write_warehouse(data, directory / "commerce.duckdb")
            workbench = Workbench(
                directory, seed=False, ai=engine, dataset_info=dataset_info(spec, data)
            )
            cases = [c for c in selected if c["dataset"] == spec["id"]]
            rng.shuffle(cases)
            for case in cases:
                if case["id"] in done:
                    continue
                predictions = []
                conditions = [False, True]
                random.Random(int(hashlib.sha256(case["id"].encode()).hexdigest()[:8], 16)).shuffle(
                    conditions
                )
                for retrieval in conditions:
                    started = time.perf_counter()
                    draft, draft_error = None, None
                    try:
                        preflight(case["question"], workbench.dataset_info)
                        draft = engine.draft(
                            case["question"],
                            "local",
                            retrieval,
                            context_override=workbench.rules,
                            dataset=workbench.dataset_info,
                        )
                    except QueryError as error:
                        draft_error = str(error)
                    elapsed = (time.perf_counter() - started) * 1000
                    for repair in [False, True]:
                        predictions.append(
                            evaluate_branch(
                                workbench, case, draft, draft_error, elapsed, retrieval, repair
                            )
                        )
                record = {
                    "case_id": case["id"],
                    "predictions": predictions,
                    "process_peak_rss_mb": peak_rss_mb(),
                    "finished": datetime.now(timezone.utc).isoformat(),
                }
                stream.write(json.dumps(record) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
                records.append(record)
                done.add(case["id"])
                report = summarize(records, suite, manifest, metadata)
                (output / "report.json").write_text(
                    json.dumps(report, indent=2) + "\n", encoding="utf-8"
                )
                counts = ", ".join(
                    f"{v['name']}={v['correct']}/{v['answerable_count']}"
                    for v in report["variants"]
                )
                print(
                    f"{len(done & selected_ids)}/{len(selected_ids)} {case['id']} | {counts}",
                    flush=True,
                )
    return summarize(records, suite, manifest, metadata)

"""Summarize actual anonymous pilot observations. Never substitutes synthetic users."""

import argparse
import json
import math
import statistics
from pathlib import Path


def analyze(observations):
    if not isinstance(observations, list):
        raise ValueError("Expected a JSON array exported by the pilot recorder")
    if not observations:
        return {
            "status": "not_run",
            "participants": 0,
            "metrics": None,
            "note": "No participant observations have been collected.",
        }
    keys = set()
    for row in observations:
        key = (row["participant_id"], row["condition"], row["task_id"])
        if key in keys:
            raise ValueError(f"Duplicate first-attempt observation: {key}")
        keys.add(key)
        if (
            len(key[0]) != 3
            or key[0][0] != "P"
            or not key[0][1:].isdigit()
            or key[1] not in {"baseline", "querylens"}
            or key[2] not in {f"T{i}" for i in range(1, 9)}
        ):
            raise ValueError("Invalid participant, condition or task")
        if row.get("consent") is not True:
            raise ValueError("Only consented anonymous observations can be analyzed")
        if row["outcome"] not in {"correct", "incorrect", "abandoned", "skipped"}:
            raise ValueError("Unknown task outcome")
        elapsed = row.get("elapsed_seconds")
        if row["outcome"] != "skipped" and (
            not isinstance(elapsed, (int, float))
            or isinstance(elapsed, bool)
            or not math.isfinite(elapsed)
            or elapsed <= 0
        ):
            raise ValueError("Attempted tasks need a positive measured duration")
        help_count = row.get("assistance_count")
        if not isinstance(help_count, int) or isinstance(help_count, bool) or help_count < 0:
            raise ValueError("Help counts must be nonnegative integers")
        if row.get("task_ease") is not None and row["task_ease"] not in {1, 2, 3, 4, 5}:
            raise ValueError("Task ease must be missing or 1 through 5")
    participants = {r["participant_id"] for r in observations}
    metrics = {}
    for condition in ["baseline", "querylens"]:
        recorded = [r for r in observations if r["condition"] == condition]
        attempted = [r for r in recorded if r["outcome"] != "skipped"]
        correct = [r for r in attempted if r["outcome"] == "correct"]
        metrics[condition] = {
            "recorded_tasks": len(recorded),
            "attempted_tasks": len(attempted),
            "skipped_tasks": len(recorded) - len(attempted),
            "correct_tasks": len(correct),
            "task_success_rate": len(correct) / len(attempted) if attempted else None,
            "unassisted_correct_tasks": sum(r["assistance_count"] == 0 for r in correct),
            "median_attempt_seconds": statistics.median(r["elapsed_seconds"] for r in attempted)
            if attempted
            else None,
            "total_help_requests": sum(r["assistance_count"] for r in attempted),
        }
    index = {(r["participant_id"], r["condition"], r["task_id"]): r for r in observations}
    paired = []
    for participant in sorted(participants):
        ratios = []
        for task in [f"T{i}" for i in range(2, 8)]:
            base = index.get((participant, "baseline", task))
            query = index.get((participant, "querylens", task))
            if base and query and base["outcome"] == query["outcome"] == "correct":
                ratios.append(
                    100
                    * (base["elapsed_seconds"] - query["elapsed_seconds"])
                    / base["elapsed_seconds"]
                )
        if ratios:
            paired.append(
                {
                    "participant_id": participant,
                    "correct_pairs": len(ratios),
                    "median_percent_time_reduction": statistics.median(ratios),
                }
            )
    expected = len(participants) * 16
    return {
        "status": "pilot_recorded"
        if len(participants) >= 5 and len(observations) == expected
        else "incomplete_pilot",
        "participants": len(participants),
        "observations": len(observations),
        "expected_observations_for_recorded_participants": expected,
        "metrics": metrics,
        "paired_correct_task_times": paired,
        "median_participant_time_reduction_pct": statistics.median(
            p["median_percent_time_reduction"] for p in paired
        )
        if paired
        else None,
        "limitations": [
            "Small convenience sample; no population-wide or business-ROI inference.",
            "Same task data in both conditions can cause learning effects; counterbalance condition order.",
            "Time reduction uses only T2–T7 pairs correct in both conditions, then a median within each participant and across participants. Failed, unrecorded and skipped tasks do not enter that timing statistic; success rates must be reported alongside it.",
            "Task-ease ratings are informal feedback, not a validated usability scale.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, default=Path(".querylens/pilot/report.json"))
    args = parser.parse_args()
    report = analyze(json.loads(args.input.read_text(encoding="utf-8")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

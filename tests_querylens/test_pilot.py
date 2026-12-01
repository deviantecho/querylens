import importlib.util
from pathlib import Path

import pytest

path = Path(__file__).parents[1] / "tools" / "pilot_report.py"
spec = importlib.util.spec_from_file_location("pilot_report", path)
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)


def observation(condition="baseline", task="T2", outcome="correct", seconds=20):
    # Synthetic analyzer test records, not real pilot observations.
    return {
        "participant_id": "P01",
        "condition": condition,
        "task_id": task,
        "consent": True,
        "outcome": outcome,
        "elapsed_seconds": seconds,
        "assistance_count": 0,
        "task_ease": None,
    }


def test_empty_pilot_is_not_reported_as_zero_success_or_real_user_evidence():
    report = pilot.analyze([])
    assert report["status"] == "not_run"
    assert report["metrics"] is None


def test_success_denominator_and_paired_correct_timing_do_not_hide_failures():
    report = pilot.analyze(
        [
            observation(seconds=20),
            observation("querylens", seconds=10),
            observation(task="T3", outcome="incorrect"),
            observation("querylens", task="T3", outcome="correct"),
            observation(task="T4", outcome="skipped", seconds=None),
        ]
    )
    assert report["status"] == "incomplete_pilot"
    assert report["metrics"]["baseline"]["task_success_rate"] == 0.5
    assert report["metrics"]["baseline"]["skipped_tasks"] == 1
    assert report["paired_correct_task_times"][0]["correct_pairs"] == 1
    assert report["median_participant_time_reduction_pct"] == 50


@pytest.mark.parametrize(
    "change",
    [
        {"consent": False},
        {"elapsed_seconds": -1},
        {"elapsed_seconds": float("nan")},
        {"assistance_count": -1},
    ],
)
def test_invalid_observations_are_rejected(change):
    with pytest.raises(ValueError):
        pilot.analyze([{**observation(), **change}])


def test_duplicate_first_attempts_are_not_silently_selected_for_best_time():
    with pytest.raises(ValueError, match="Duplicate"):
        pilot.analyze([observation(), observation(seconds=1)])

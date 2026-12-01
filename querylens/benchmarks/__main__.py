import argparse
import json
from pathlib import Path

from querylens.benchmarks.data import ROOT
from querylens.benchmarks.runner import run, verify
from querylens.model_download import FILENAME


def main():
    parser = argparse.ArgumentParser(
        description="Frozen public-data evaluation; CPU-local, no hosted APIs"
    )
    parser.add_argument("action", choices=["verify", "run"])
    parser.add_argument(
        "--output", type=Path, default=ROOT / ".querylens" / "benchmark-runs" / "v1"
    )
    parser.add_argument(
        "--model-path", type=Path, default=ROOT / ".querylens" / "models" / FILENAME
    )
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--max-cases", type=int)
    args = parser.parse_args()
    if args.max_cases is not None and args.max_cases < 1:
        parser.error("--max-cases must be positive; partial runs are explicitly marked incomplete")
    if args.action == "verify":
        print(json.dumps(verify(), indent=2))
    else:
        report = run(args.output, args.model_path, args.resume, args.max_cases)
        print(
            json.dumps(
                {k: v for k, v in report.items() if k not in {"cases", "datasets"}}, indent=2
            )
        )


if __name__ == "__main__":
    main()

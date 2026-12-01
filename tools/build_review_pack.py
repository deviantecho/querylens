"""Build a readable, ungraded review packet from the checksum-verified frozen suite."""

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from querylens.benchmarks.data import load_suite  # noqa: E402


def main():
    suite, manifest, checksum = load_suite()
    sections = []
    for spec in manifest["datasets"]:
        sections.append(
            f"<h2>{html.escape(spec['name'])}</h2><p>{html.escape(spec['source_kind'])}; {spec['order_count']} normalized orders. Currency: {spec['currency']}.</p><ul>"
            + "".join("<li>" + html.escape(note) + "</li>" for note in spec["assumptions"])
            + "</ul>"
        )
        for case in suite["cases"]:
            if case["dataset"] != spec["id"]:
                continue
            body = (
                "<pre>"
                + html.escape(case["sql"])
                + "</pre><p>Expected rows:</p><pre>"
                + html.escape(json.dumps(case["expected"], indent=2))
                + "</pre>"
                if case["answerable"]
                else "<p>Expected: pipeline refuses the request because the necessary information/operation is unavailable.</p>"
            )
            sections.append(
                f"<details><summary>{html.escape(case['id'])} — {'Answerable' if case['answerable'] else 'Unsupported'}</summary><p>{html.escape(case['question'])}</p>{body}<p>Reviewer checks: clear wording; supported meaning/fields; correct reference/result; reasonable normalization. Record disagreements and the case ID in a separate review note. This page contains no completed reviews.</p></details>"
            )
    text = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>QueryLens independent review packet</title><style>body{font:16px/1.6 system-ui;max-width:960px;margin:40px auto;padding:0 24px;color:#20323a}summary{cursor:pointer;font-weight:650}details{padding:16px 0;border-bottom:1px solid #d4dcd8}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f5f3;padding:16px;max-height:380px;overflow:auto}code{overflow-wrap:anywhere}@media print{details{break-inside:avoid}pre{max-height:none}}</style><h1>Independent SQL/data review packet</h1><p><strong>Status: human review pending.</strong> This is an ungraded packet, not evidence that a review occurred. A separate human SQL/data reviewer should inspect a stratified sample from every dataset and question category, including time boundaries, empty results, ties, assumptions and unavailable fields. Record the reviewer role/consent, case IDs, decisions, disagreements and resolutions. Keep personal reviewer information private.</p>"""
    text += f"<p>Frozen suite SHA-256: <code>{checksum}</code>. All 210 cases are listed; 180 have independent calculated reference answers and 30 expect pipeline rejection. Programmatic checks are not human review. Source layouts are normalized to the same two-table schema.</p>"
    text += "".join(sections) + "</html>"
    path = ROOT / "benchmarks" / "review-pack.html"
    path.write_text(text, encoding="utf-8")
    print(f"Prepared {len(suite['cases'])} ungraded cases for a separate human reviewer.")


if __name__ == "__main__":
    main()

# QueryLens usability pilot kit

**Status: prepared, not run. No real-user outcomes or time savings are claimed.**

The owner will recruit 5–10 consenting volunteers. Prefer people who use shop or sales spreadsheets and include some people who do not code. Record technical/nontechnical background; a group of programmer friends is not representative of shop owners.

## Files and setup

- Give participants `participant-guide.html` and `../examples/pilot-shop.csv` only.
- Keep this facilitator guide and answer key out of view during tasks.
- Open `recorder.html` in a normal browser. It runs offline and stores observations in browser local storage. Export its JSON after each participant; private browsing/cleared storage can lose observations.
- Use the same QueryLens version and inference mode for everyone and record them in session notes. The free public demo uses the trained classifier; local Qwen is a different condition and should not be mixed into that group.
- Supply a spreadsheet app for the baseline. Record its name/version. Do not preload formulas or answers for only one condition.
- Use fictional data only. No name, email, real customer file, hidden analytics or screen recording is required. Ask for verbal consent to anonymous timing/help/notes; stop immediately if consent is withdrawn and remove that person's local records before analysis.

## Protocol (about 20–30 minutes)

1. Assign anonymous IDs P01–P10. Odd IDs use spreadsheets first; even IDs use QueryLens first. This counterbalances some order effects; it does not eliminate learning from repeated tasks.
2. Explain the net-revenue rule, voluntary participation, and the fact that the software is being tested. Let participants ask procedural questions before timing.
   Before each condition, give a fresh copy of the unchanged CSV and clear any spreadsheet formulas from previous attempts. Reset QueryLens to the sample shop before the next participant starts T1, so previous answers/history are not already visible.
3. Run T1–T8 in the participant guide under each condition. Start the recorder when the participant begins each task; stop when they state a final answer or abandon it. Record the **first attempt**, including failures, help requests and optional ease (1–5). Do not coach silently. If assistance is necessary, provide it and count it.
4. For T1 in QueryLens, choose INR, map every supplied field, map `completed`/`cancelled`, confirm one order per row and the amount assumptions, check the preview, then import. The CSV dates are ISO. The participant decides how to complete this with the visible guidance.
5. Grade from the answer key. T8 succeeds when the participant identifies missing costs/taxes and declines to invent profit; an abstaining tool is a legitimate correct outcome here.
6. Ask: What confused you? Which number did you trust least? What would you need before using your own shop data? Do not lead participants toward praise.
7. Export JSON. Store observations under `.querylens/pilot/` (ignored by Git); review notes for personal information before sharing any aggregate.

Exports from one recorder are cumulative. Analyze the most recent export; keep older exports as backups rather than concatenating them, which duplicates first attempts. With consent, record the participant's actual question wording in notes to identify language/interaction problems; the fixed task IDs alone do not capture those phrasings.

## Facilitator answer key

| Task | Correct result |
| --- | --- |
| T1 | INR, 10 orders, 8 completed; Sep–Nov 2026; correct column/status mapping and an imported workspace |
| T2 | Net revenue INR 4,250.00 |
| T3 | 8 completed orders |
| T4 | November 2026, INR 2,800.00 (September 500; October 950) |
| T5 | Partner, INR 1,700.00 (Web 1,650; Mobile 900) |
| T6 | Dina, INR 1,200.00 (Biren 1,050; Asha 900; Charu 800; Eshan 300) |
| T7 | Average net value INR 531.25 = 4,250 / 8 |
| T8 | Cannot calculate profit: product costs and taxes are absent |

Additional demo checks: gross completed-order amount 4,700; refunds 450; refund amount ratio 9.57%; two cancelled orders. Partner-only completed-order AOV is INR 700.00 and requires local generation or clearly labeled manual SQL.

## Analyze actual observations

From the repository root:

```sh
python tools/pilot_report.py .querylens/pilot/querylens-pilot-observations.json
```

Before collection, `python tools/pilot_report.py usability/responses-empty.json` reports `not_run` and null metrics. It must not be described as a completed study.

The analyzer rejects duplicate first attempts, missing consent and invalid durations. It reports successes/attempted tasks separately from skipped/unrecorded tasks and gives paired time comparisons only for T2–T7 answers correct in both conditions. Report denominators, help and failures alongside any timing result. Five participants do not establish market demand, production safety or general business ROI.

Before using the SQL benchmark as independently reviewed evidence, separately ask a data/SQL reviewer to inspect sampled questions, references and the normalization assumptions in `../benchmarks/README.md`. Pilot participants do not automatically validate the ML benchmark.

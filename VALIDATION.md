# QueryLens validation

Reviewed: **2 December 2026 (IST)**. Application package version: **0.5.0**.
The automated checks, model experiments and deployment checks below are separate
forms of evidence; passing software tests does not make model accuracy 100%.

## Automated software and analytical checks

The current local suite contains **162 tests** (119 at the 2 December review;
three dataset-generation tests added 25 December 2026, nine hosted
hostname-validation tests added 26 December 2026, nine CLI
argument-validation tests added 27 December 2026, six model-download
checksum-verification tests added 28 December 2026, five
result-equivalence tests added 29 December 2026, two atomic
warehouse-write tests added 30 December 2026, seven catalog
rule-retrieval and example-lookup tests added 1 January 2027, and two
cast result-type tests added 2 January 2027). All passed on
Python 3.11 / Windows at the review, and the full suite passed on
Python 3.12 / Linux on 26 December 2026. Nine original analytical regression cases also passed against separate
Decimal calculations, and all **180 answerable public-data references** agreed
between independent Python/Decimal calculations and executable reference SQL.
The machine-readable record is [validation-v05.json](reports/validation-v05.json).

| Area | Verification |
| --- | --- |
| Compiler | Calculated-field dependencies/cycles, SQL scopes, aliases, CTE collisions, joins, UNIONs and deterministic expansion |
| Execution | Read-only storage, disabled external access, reviewed plans, deadlines, row caps and nine independent analytical checks |
| Classifier/retrieval | Disjoint splits, fitted inference, abstention, artifact integrity/reload, and exclusion of held-out questions from retrieval |
| Generated SQL | Structured responses, unsafe SQL rejection, explicit filter constraints, completed-order averages, missing joins and one-attempt repair |
| Paired experiment | Shared initial drafts, repair only after rejection, immutable recorded traces, frozen suite checksums and all 180 reference answers |
| HTTP/session behavior | Request tokens, Host/Origin checks, per-session plans/history, foreign-plan denial, request/resource limits and session expiry |
| CSV/XLSX input | Worksheet selection, locale/currency/status choices, malformed records, duplicate IDs, formula/error rejection and expansion/row bounds |
| Upload lifecycle | Checked totals, unavailable/assumed fields, replacement/reset, stale-plan denial, isolation and Windows temporary-file cleanup |
| Pilot analyzer | Empty input reports not-run, invalid/duplicate observations rejected, failures/skips separated and correctly paired timing denominators |

Ruff lint/format checks pass for application, tests and tools. Node syntax checks
pass for both application scripts and the pilot recorder script. The CI workflow
repeats software tests, the nine analytical checks, reference verification and an
empty-pilot check on Ubuntu. See [GitHub Actions](https://github.com/deviantecho/querylens/actions/workflows/ci.yml)
for the status of a particular commit. CI does not download Qwen weights or run
the CPU language-model experiments; model adapters are simulated in unit tests.

## Current CPU-local model experiments

The frozen suite contains **210 dataset/question cases**: 180 answerable and 30
unsupported, with 70 cases per source family. It has **142 distinct question
texts and 34 template signatures**; cases repeat across datasets and are
correlated. UCI is real retail data; Chinook and Northwind are fictional public
samples. All three are normalized into the same two-table schema. Questions are
AI-assisted/programmatic and **independent human review is pending**.

| Additional business rules | One repair attempt | Reference agreement | Unsupported pipeline rejection | Warm median | Warm p95 |
| --- | --- | --- | --- | --- | --- |
| Off | Off | 85/180 (47.22%) | 28/30 | 9.72 s | 15.45 s |
| Off | On | 85/180 (47.22%) | 28/30 | 10.14 s | 18.17 s |
| On | Off | 70/180 (38.89%) | 30/30 | 11.43 s | 16.68 s |
| On | On | 70/180 (38.89%) | 30/30 | 12.15 s | 33.85 s |

Peak process resident memory was **1,972 MiB**, including Python and the local
model, measured over the whole run rather than per condition. Hardware: Intel
Core i7-13700H, eight inference threads, no GPU layers. Qwen2.5-Coder-1.5B-Instruct
Q4_K_M used temperature 0, seed 42, context 4096 and maximum 384 output tokens.
Full source/model fingerprints, versions, failures and timings are preserved in
[the report](reports/BENCHMARK_V1.md) and [case evidence](reports/benchmark-v1.json).

The upload path supplies all six business rules when context is on; it does not
select training examples with TF-IDF. Repair-on/off branches share each initial
draft. Warm latency includes failed answerable drafts and excludes initial model
loading. Unsupported rejections include deterministic checks and SQL failures,
not just model refusals. Strict result-shape/date/order contracts can reject a
different useful presentation; these are reference-result agreement scores,
not independently reviewed business-answer accuracy. Context reduced agreement
and repair did not improve it in this run. Those findings remain published.

The separate [known-case development probe](reports/development-regressions-v05.json)
uses actual query-dependent TF-IDF retrieval on the original synthetic shop and
tests the historical twelve cases with current code. They are known development
regressions, **not a held-out test**. Keep their results separate from the public
data experiment. The probe retains initial drafts, repair traces and failures.
It matched 7/12 without TF-IDF retrieval and 11/12 with it, with no score gain
from repair. Retrieved drafts correctly answer both historical failures:
Partner average 365.20 and North completed count 517. The remaining January
failure selects one day instead of the month. See the
[development analysis](reports/DEVELOPMENT_V05.md).

## Historical experiments

The classifier's preserved held-out report records 30/36 correct intent labels,
macro F1 0.8361 and 26/27 correct accepted predictions at 75% coverage. It used
108 training / 27 development / 36 test questions and nine report types. Twelve
separate unsupported test questions were rejected.

The archived 0.4 generation experiment records 5/12 correct without retrieval
and 10/12 with retrieval, with repair disabled. It is a small curated synthetic
experiment using a different context path; do not merge its denominator with
the new suite or credit that increase to repair. Original reports remain
unchanged in [reports](reports/README.md).

## Browser workflow and pilot readiness

The current local browser flow was checked with the actual fictional
[ten-order INR file](examples/pilot-shop.csv): upload, inspect/match fields,
confirm currency/statuses, preview, import, draft/review/execute and dashboard.
Preview and query returned net revenue 4,250; completed count 8; average order
value 531.25; refund amount ratio 9.57%. Monetary displays preserve cents.

The [pilot kit](usability/README.md) includes participant tasks, facilitator
answers, an offline timer/recorder and an analyzer. Browser checks verified
participant-code/consent validation and timer controls without saving fake
observations. **The owner will run the real 5-10-person pilot later.** There are
no measured real-user task-success rates, time savings, adoption or business ROI.
The separate 210-case human review packet also remains unreviewed.

## Public deployment evidence

Version 0.5 application commit `1690912` passed [Linux CI](https://github.com/deviantecho/querylens/actions/runs/46762742434)
and went live in deploy `dep-dc7krrmc6qcc73a4uegg`. HTTPS checks verified health,
bootstrap, all four saved conditions, fictional INR upload/preview/import,
classifier query returning 4,250, separate-session sample data and reset.
The new AI Lab table was inspected in a real browser. See
[the release evidence](reports/live-verification-v05.json) for scope and time.

The earlier 0.4 upload deployment was verified at commit `16c9302`, Render deploy
`dep-dbm1r66c6qcc73fnjgsg`. That historical verification included HTTPS health,
bootstrap, classifier plans, reviewed execution, cross-session isolation and a
real fictional INR upload/preview/query/reset. It is not proof that a later
commit has deployed. Current deployment details are recorded in [DEPLOYMENT.md](DEPLOYMENT.md).

The free public service runs the classifier and SQL workbench. Qwen generation
and these measured experiments run locally. This validation does not establish
production capacity, arbitrary-schema accuracy or a security audit.

## Reproduce

```sh
python -m pytest
ruff check querylens tests_querylens tools
ruff format --check querylens tests_querylens tools
node --check querylens/static/app.js
node --check querylens/static/upload.js
python -m querylens --eval
python -m querylens.benchmarks verify
python tools/pilot_report.py usability/responses-empty.json
# Optional local weights/runtime required:
python -m querylens.benchmarks run --output .querylens/benchmark-runs/my-run
python tools/publish_benchmark_report.py .querylens/benchmark-runs/my-run
```

See [benchmark methods](benchmarks/README.md) and [MODEL_CARD.md](MODEL_CARD.md).

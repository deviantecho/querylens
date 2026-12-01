# QueryLens public-data evaluation, version 1

This frozen suite contains **210 dataset/question cases: 180 answerable and 30 unsupported**, using **142 distinct question texts and 34 template signatures**. Each of three external dataset families has 60 answerable cases and 10 unsupported requests. It evaluates local Qwen inference on data normalized into QueryLens's existing `orders`/`customers` schema.

**Human review is pending.** Questions were authored with AI assistance and generated programmatically. They repeat templates across datasets and are not 210 independent human questions. This is not a public leaderboard, blinded external test, arbitrary-schema benchmark, real-user study or production-accuracy estimate.

## Sources and transformation

| Family | Nature | Mapping |
| --- | --- | --- |
| [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail) | Real UK retail transactions; CC BY 4.0 | Aggregate invoice lines with Decimal; country becomes region; C-prefixed cancellation invoices contribute zero modeled revenue |
| [Chinook](https://github.com/lerocha/chinook-database) | Fictional public music-store sample; MIT | One invoice is one completed order; customer country becomes region |
| [Northwind SQLite](https://github.com/jpwhite3/northwind-SQLite3) | Fictional public wholesale sample; MIT | Shipped orders only; sum quantity × unit price × (1 − discount), excluding freight; customer country becomes region |

UCI attribution: Daqing Chen (2015), *Online Retail*, UCI Machine Learning Repository, DOI [10.24432/C5BW33](https://doi.org/10.24432/C5BW33), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The other copyright/license notices are retained beside the CSVs in `examples/benchmark-data/`. The application license does not replace dataset licenses.

The source files are pinned by URL/revision and SHA-256. Sources and transformations are recorded in `datasets.json`. Source downloads stay in ignored `.querylens/benchmark_sources/`. Derived fixtures are committed so tests work offline. They contain no source customer contact details; identifiers and names use stable anonymous fixture labels.

Checksum-pinned JSON/CSV fixtures use intentional CRLF bytes, emitted explicitly by the preparation script and preserved by `.gitattributes` on Windows/Linux/CI. Other source files retain normal LF handling. A line-ending-only rewrite of a frozen fixture is a checksum change and must not happen silently.

At most 1,800 invoices/orders per family are selected using a deterministic SHA-256 ranking of original order IDs, after limiting the reporting window to at most 3,650 days. Chinook has 412 invoices. CSVs fit the guided upload's row/size/window limits. This subset and its rounding/mapping rules are part of the task definition.

Refund amounts and sales channels are **unavailable** in these sources after normalization. Placeholder zeros/Unspecified values must not be treated as measured refund/channel facts. UCI cancellations are not reconstructed into refunds linked to original sales. Chinook/Northwind USD labels are explicit sample currency assumptions; UCI uses GBP. No currency conversion or accounting-grade net-sales claim is made.

## Question/reference contract

- Overall totals/counts/averages, dates, customer-region joins, combined filters, amount thresholds, grouped trends and top customers are covered.
- Unsupported requests include unavailable costs, products, emails, refunds, channels, forecasts, external exchange rates, writes and an underspecified judgment.
- Questions and reference SQL are in `suite-v1.json`; expected values are also computed by a separate Python/Decimal implementation in `querylens/benchmarks/oracle.py`.
- `python -m querylens.benchmarks verify` compares **all 180** frozen answers with the independent calculation and with executable reference SQL. This verifies the references; it is not an AI accuracy score or independent human approval.
- Exact normalized questions are excluded from existing train/dev/test intent questions and from retrieval. Benchmark SQL/answers are never included in model prompts or the retrieval index. The author has seen the authored questions; they are not blind external evidence.
- The final suite checksum is in `suite-v1.sha256`. Dataset CSVs have separate manifest checksums. Preparation errors/ambiguous wording were corrected before the first inference run; later model-output inspection must not silently change a frozen suite.
- The original twelve SQL questions are retained as historical/development regressions. Fixing those failures does not establish improvement on unseen data.

## Controlled comparisons and metrics

Four conditions cross the context flag off/on and automatic repair off/on. When preflight permits generation, the model produces **one first draft** for each question/context condition. Its repair/no-repair branches share that draft. Only a rejected draft can invoke one additional repair. Known missing fields can be rejected before any generation. No result is silently rewritten and every accepted query still goes through SQL validation and the question-constraint checks.

The API's retrieval flag on the uploaded-data path supplies **all six uploaded-data business rules**; it does not perform query-dependent TF-IDF selection there. Both conditions receive the same base schema, date range, currency, unavailable fields and assumptions. Thus this is a business-context/repair ablation. The original synthetic-warehouse path performs TF-IDF retrieval over schema, rules and training examples. That path is separately exercised on the known twelve development cases by `tools/run_development_probe.py`. Neither comparison should be described as the other experiment with a larger denominator.

Execution-result comparison ignores column aliases, checks ordering when requested and uses numeric tolerance `rel_tol=1e-6, abs_tol=0.02`. At large amounts, the relative tolerance can exceed two cents. This is an experimental SQL-result grader, not accounting-grade reconciliation.

The grader also requires the expected output shape and value representation. A differently formatted month label or extra output column can fail exact result agreement even when a human finds the answer useful. Human review should examine such disagreements before treating the metric as real-world answer quality. For repairs that fail before returning a complete replacement, the diagnostic trace can retain the original candidate SQL; inspect the error rather than assuming it is a second completed draft.

Primary correctness is execution-result agreement over **all 180 answerable cases**, including refusals/errors as incorrect. Unsupported pipeline rejection has a separate denominator of 30 and includes pre-inference field checks; it is not a pure model-refusal score. Per-source and per-category breakdowns and every generated query/error remain in the report.

Latency is measured draft time plus branch validation/repair/execution time. These are paired counterfactual branches, not four independent runs. Warm median/p95 exclude the initial model-loading draft, include failed answerable cases and separate unsupported requests. Cold loading is retained in traces. The run uses one sequential CPU inference process on a normal desktop, not an isolated performance lab or concurrent load test.

Memory is the OS-measured process lifetime peak resident working set, including Python, classifier, model and reporting overhead. It is not per-condition memory or GPU usage. Hardware, model checksum, library versions, code checksum, context/output budgets, seed and source commit are retained. The code checksum identifies the actual working source even when it differs from the recorded Git commit.

Wilson intervals are descriptive summaries only; repeated question templates violate a simple independent-trials interpretation. Do not claim statistical significance from these intervals.

## Reproduce

Use a source checkout with `benchmarks/` and `examples/`, the normal project environment, and the optional local model runtime described in the main README. No hosted model API is used.

```sh
python -m querylens.benchmarks verify
python -m querylens.benchmarks run --output .querylens/benchmark-runs/reproduction
# If interrupted, resume only with matching suite, model, code and library versions:
python -m querylens.benchmarks run --output .querylens/benchmark-runs/reproduction --resume
```

The first preparation can be recreated from `tools/prepare_benchmark_data.py` in a fresh checkout/output copy after retaining the current frozen version. It refuses to overwrite a frozen suite. Dataset downloads are checksum-verified before use. A partial `--max-cases` run is explicitly incomplete and must not replace a complete public result.

Completed runs can be published into the repository's reports with `python tools/publish_benchmark_report.py RUN_DIRECTORY`. The publisher requires all 210 cases, matching provenance and all four conditions. Runtime weights, databases and checkpoints stay ignored.

## Independent review checklist

Before calling this independently reviewed, ask a separate SQL/data reviewer to inspect at least a stratified sample from every source and question category, including empty results, ties, cancellations, time boundaries and missing fields. Review the source transformations too. Record reviewer consent, exact suite checksum, case IDs, disagreements and resolutions. A code-generated oracle, another AI pass or a usability participant is not a substitute for that review. No such review is currently claimed.

Open [review-pack.html](review-pack.html) locally for a readable, ungraded packet containing all 210 questions and reference results. Rebuild it with `python tools/build_review_pack.py` if a separately versioned suite is introduced. The packet itself does not change review status.

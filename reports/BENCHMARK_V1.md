# Public-data local Qwen evaluation, version 1

Completed CPU-local business-context/repair experiment on **180 answerable and 30 unsupported questions** across three normalized external dataset families. One source contains real transactions; two are fictional public sample databases. Questions are AI-assisted and templated; **independent human review is pending**. Internal condition names retain the API's retrieval flag; on this upload path it controls inclusion of all uploaded business rules, not a TF-IDF search over examples.

| Condition | Correct / 180 | Unsupported rejected / 30 | Warm median | Warm p95 | Repairs invoked |
| --- | --- | --- | --- | --- | --- |
| no_retrieval_no_repair | 85/180 (47.2%) | 28/30 | 9.72 s | 15.45 s | 0 |
| no_retrieval_repair | 85/180 (47.2%) | 28/30 | 10.14 s | 18.17 s | 62 |
| retrieval_no_repair | 70/180 (38.9%) | 30/30 | 11.43 s | 16.68 s | 0 |
| retrieval_repair | 70/180 (38.9%) | 30/30 | 12.15 s | 33.85 s | 65 |

## Results by dataset

| Dataset | no_retrieval_no_repair | no_retrieval_repair | retrieval_no_repair | retrieval_repair |
| --- | --- | --- | --- | --- |
| UCI Online Retail subset | 27/60 | 27/60 | 24/60 | 24/60 |
| Chinook music-store sample | 39/60 | 39/60 | 31/60 | 31/60 |
| Northwind wholesale sample | 19/60 | 19/60 | 15/60 | 15/60 |

## Failure analysis

Counts below cover all four paired conditions; they are condition-level outcomes, not independent questions.

| Outcome among answerable cases | Count |
| --- | --- |
| Executed; results differ from the reference contract | 152 |
| QueryError | 106 |
| SemanticGuardError | 84 |
| ConversionException | 68 |

## Measurement conditions

- Question diversity: 210 dataset/question cases, 142 distinct question texts and 34 template signatures. These are not 210 independent human questions.
- CPU: 13th Gen Intel(R) Core(TM) i7-13700H; 8 inference threads; no GPU layers.
- Process lifetime peak resident memory: **1,972.00 MiB**. This includes Python, classifier, model and report overhead, not just model weights.
- Model: `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf`; SHA-256 `cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046`.
- Frozen suite SHA-256: `d32291017c9bef9af66c298aded1f9c55768699785032ba9d2528bae3af3a31e`.
- Evaluated working-source SHA-256: `0d1775ecb2a194bcd558b703b97ad226782567897d5393c173eaa8c4e29ea150`. Source commit at launch: `86ba312934d6e980b1b9fa96d9bf5f53d211328b`; the working-source hash includes the uncommitted implementation actually evaluated.
- Repair/no-repair conditions share each first draft. Latency is measured draft time plus measured branch work; these are paired branches, not four independent runs.
- Warm latency excludes the initial model-loading draft, includes failed answerable cases and measures unsupported requests separately. This is a sequential desktop run, not a load test.
- Unsupported rejection includes deterministic preflight/SQL/semantic checks; it is not a pure LLM-refusal score.
- Templating creates correlated cases. Wilson intervals in JSON are descriptive, not proof of statistical significance.
- Source schemas are normalized to the existing two-table QueryLens model. The result does not establish arbitrary-schema or production accuracy.

The full queries, outputs, errors, timings, versions and case IDs are retained in [benchmark-v1.json](benchmark-v1.json). Reproduction and dataset limitations are in [the evaluation guide](../benchmarks/README.md). The original 12-question experiment remains separate historical evidence.

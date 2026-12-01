# Measured local AI results

## Current evaluation versus historical evidence

Version 0.5 adds a separate [210-case evaluation](../benchmarks/README.md)
on three normalized public dataset families. It compares additional business rules
and repair, checks references with separate calculations, and measures warm
median/p95 latency and peak process memory. Questions are AI-assisted;
independent human review is pending. A complete published run is summarized in `BENCHMARK_V1.md` with full
case-level evidence in `benchmark-v1.json`; partial runs never replace it.

The complete run matched **85/180** reference answers with business rules off
and **70/180** with them on. Repair did not increase either count. Unsupported
pipeline rejections were respectively 28/30 and 30/30. Warm p95 ranged from
15.45 to 33.85 seconds and process peak memory was 1,972 MiB. These are strict
reference-result agreement measurements, including output-shape requirements.
The 210 cases have 142 distinct texts and 34 template signatures; repeated
templates and one normalized schema limit generalization claims. The results
do not support presenting added context or repair as an accuracy improvement.

Current code also has a separate [known-case development probe](DEVELOPMENT_V05.md)
for actual TF-IDF retrieval on the original synthetic warehouse, and a
[software/reference verification record](validation-v05.json). Neither is an
independent human review or a real-user study.

The classifier and 12-question generation results below are preserved historical
experiments. The generation prompt/checks changed in 0.5, and the public-data
retrieval path supplies uploaded-data rules rather than the original synthetic
warehouse's retrieved training examples. Do not merge their denominators or
attribute their improvement to repair: the historical ablation disabled repair.

## Archived 0.4 measurements

Documentation reviewed: 5 November 2026. The underlying JSON reports preserve
the original experiment outputs; this documentation update does not replace
them with a fresh benchmark run.

These results come from actual local classifier training and CPU-local language
model inference on the bundled synthetic commerce warehouse. No hosted API was
used. The corpus is small and curated, so scores are demonstration results, not
production accuracy estimates.

Version 0.4.0 added [uploaded shop workspaces](../UPLOAD_GUIDE.md). These archived
scores still describe the original synthetic warehouse and prompt path. Uploads
are not training data, and no new generation-quality benchmark is claimed for
uploaded shops by those historical reports.

## Live demo and archived evidence

The [public AI Lab](https://querylens-deviantecho.onrender.com) displays the
saved generation report below. It runs the trained intent classifier live;
Qwen generation is available in the local installation. The LLM latency figures
were measured on the local CPU described below, not on the free Render host.

| File | Evidence |
| --- | --- |
| [intent-report.json](intent-report.json) | Classifier training hash, thresholds, versions, test predictions, OOD outcomes, per-class scores, and confusion matrix |
| [ai-evaluation.json](ai-evaluation.json) | Four inference variants, generated SQL, outputs/errors, correctness, latency, intervals, and unsupported-request outcomes |
| [model-manifest.json](model-manifest.json) | Exact pretrained model repository revision, file, checksum, byte size, license, and source URL used in the recorded run |

The generation run was saved at 2026-11-04 20:09:39 UTC, which is
5 November 2026 at 01:39:39 IST. Its model-definition fingerprint is
`5ee8ade794e8f1fc`. The fingerprint identifies the business-model definitions;
it is separate from the package version and Git commit.

## Trained intent classifier

108 training / 27 development / 36 held-out test questions, nine report intents.
There are also 8 dev and 12 test unsupported questions.

| Metric | Measured result |
| --- | --- |
| Held-out intent accuracy | 83.33% (30/36) |
| Macro F1 | 0.8361 |
| Accepted coverage | 75.00% (27/36) |
| Accuracy on accepted questions | 96.30% (26/27) |
| Test unsupported-question rejection | 100% (12/12) |

The threshold uses development data only. The test confusion matrix, per-class
metrics, individual predictions, model/library versions, and training-data hash
are in [intent-report.json](intent-report.json). Classifier routing is a bounded template-based
baseline; filtered questions in the SQL benchmark expose its limitations.

## Generated SQL: execution accuracy

All four variants received the same twelve answerable questions. Reference
results were obtained from pre-authored reference SQL. Row order is checked when
requested. Automatic repair was disabled for these comparisons.

| Variant | Correct / total | Execution accuracy | Valid SQL | Mean latency |
| --- | --- | --- | --- | --- |
| Exact example lookup | 0/12 | 0.00% | 0.00% | 1.38 ms |
| Trained intent router | 5/12 | 41.67% | 66.67% | 34.27 ms |
| Local LLM, no retrieval | 5/12 | 41.67% | 91.67% | 9.02 s |
| Local LLM, retrieved context | 10/12 | 83.33% | 91.67% | 15.01 s |

For the retrieval-assisted result, the 95% Wilson interval is approximately
55.2%–95.3%. That wide interval reflects the sample size. The comparison is a
descriptive single-run ablation, not proof of general or statistically established
improvement. Example/intent baselines have a narrower supported task scope.

The full report retains all outputs and failures in [ai-evaluation.json](ai-evaluation.json). Two
retrieval-assisted cases failed: one used an unfiltered revenue numerator for a
Partner-only average, and another referenced the customer region without the
required join. Valid SQL can still be semantically wrong.

Three additional unsupported/write requests were checked separately. Pipeline
rejections include explicit model abstentions and SQL-validation failures; they
are not an independent model-refusal accuracy score. The no-retrieval model also
returned plausible-looking but wrong queries for unavailable profit/forecast data.

## Model and provenance

- Qwen2.5-Coder-1.5B-Instruct GGUF, Q4_K_M, pretrained public weights.
- CPU inference through llama-cpp-python 0.3.36, 8 threads, temperature 0, seed 42.
- Intel Core i7-13700H, 16 GB system RAM. No GPU acceleration was used.
- Published model SHA-256: `cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046`.
- Pinned upstream revision and file details are in `model-manifest.json`.
- Training and evaluation datasets are in `querylens/ai/data/`; the test split is
  excluded from training and retrieval indexing.

## Reproduce or replace a report

From the repository root after installation:

```sh
python -m querylens --train-ml
python -m querylens --ai-eval --skip-llm
# Requires the optional local runtime and downloaded Qwen weights:
python -m querylens --ai-eval
```

Classifier artifacts/report are generated under `.querylens/ai/`. Both
generation commands write `.querylens/reports/ai-evaluation.json`; `--skip-llm`
produces only the two inexpensive baselines and replaces that local output.
The public entry point copies the checked-in `reports/ai-evaluation.json` into
its runtime report directory at startup.

Updating public evidence is a separate, deliberate step: review the full new
run, compare its manifest and sample counts, retain failures, then update the
checked-in report and every table that cites it. A later model download may
resolve a different upstream revision; the archived manifest identifies the
weights used here. Keep `.querylens/`, weights, databases, and joblib artifacts
out of Git.

See the [model card](../MODEL_CARD.md) for methodology and limitations,
[validation guide](../VALIDATION.md) for application tests, and
[deployment guide](../DEPLOYMENT.md) for hosted behavior.

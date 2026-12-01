# QueryLens AI model card

## Version 0.5: separate public-data evaluation and question constraints

The [210-case evaluation](benchmarks/README.md) uses 180 answerable and 30
unsupported requests across three normalized external dataset families: real UCI
retail transactions and the fictional Chinook/Northwind samples. Its question
templates are AI-assisted, repeated across sources and not independently
human-reviewed. Its reference answers are checked against separate Decimal-based
calculations and executable SQL. This does not make it a blind or arbitrary-schema
benchmark. Refer to that guide and its complete saved report for current evidence.

Generated local/Ollama drafts now receive conservative checks for single explicitly
named regions/channels; direct average-net-order calculations must exclude
cancelled orders. Known unavailable dimensions and actual-refund questions on
assumed/missing refund fields can be rejected before inference. A local draft
rejected by SQL/constraint validation can receive one repair; both failed attempts
remain diagnostic evidence. These checks cover a narrow subset of meaning and
can reject valid complex/conditional SQL. They are not a general proof of answer
correctness, and user-written SQL remains a separate, explicitly manual path.

The prompt also clarifies joined customer regions, filters before aggregation and
consistent populations in averages/ratios. The original synthetic 12-question
generation scores below are **archived 0.4 evidence**: the current prompt/checks
have changed. A rerun of those questions with current code is a development
regression, not a reproduction of the original experiment or an untouched test.
For the original implementation, use source commit `86ba312` and its pinned
model/runtime details. The 108/27/36 classifier dataset and training procedure are
unchanged; uploaded order records are not classifier training data.

## Uploaded shop data in version 0.4.0

The [guided upload](UPLOAD_GUIDE.md) changes the warehouse used by the existing
report templates; it does not retrain the classifier or expand its nine intent
labels. Uploaded records never enter the training corpus or archived benchmark
reports. Missing dimensions are disclosed and explicitly referenced unavailable
fields are rejected during planning.

Uploaded workspaces supply their own period, currency, available-field rules,
and review context. Optional local Qwen receives that dataset context even when
additional context retrieval is off; Ollama receives the uploaded business rules.
The sample classifier/generation scores below remain historical results on
curated synthetic questions and the original sample warehouse. They do not
measure answer quality on newly uploaded shops or the updated prompt path.

Documentation reviewed: 5 November 2026. The recorded experiment outputs in
[`reports/`](reports/README.md) retain their original measurements and timestamps.

## Components and intended use

QueryLens has two distinct learned components. The supervised intent classifier
is trained inside this project from a small labeled English question corpus.
The Qwen language model uses pretrained public weights for local SQL generation.
It was not pretrained or fine-tuned by this project.

The target is an English, synthetic commerce analytics demonstration using two
modeled tables. Neither model is suitable for unsupervised financial decisions,
arbitrary databases, or claims of general business-question accuracy.

## Where inference runs

The [public demo](https://querylens-deviantecho.onrender.com) runs the trained
intent classifier and fixed example library. Its SQL editor accepts reviewed
read-only queries. The hosted entry point forces intent mode; the public API
rejects requests for Qwen or Ollama generation, and the UI disables Qwen.

Qwen GGUF and optional Ollama generation run in the local installation. The
free Render instance has 512 MB RAM, so it does not load the 1.12 GB GGUF file.
The public AI Lab displays a copy of the saved local Qwen evaluation alongside
the classifier report. Displaying those scores does not run the language model
on the hosted service or measure hosted LLM latency. See [DEPLOYMENT.md](DEPLOYMENT.md).

## Supervised NLP classifier

- Features: word TF-IDF unigrams/bigrams and character TF-IDF 3–5 grams.
- Estimator: logistic regression with C=6 and seed 42.
- Calibration: sigmoid calibration over three stratified folds. Each fold fits
  the entire text-feature/classifier pipeline, keeping held-out fold documents
  out of that fold's vocabulary and IDF fit.
- Classes: nine unfiltered report intents, each mapped to approved SQL.
- Data: 108 train, 27 dev, and 36 test questions, plus 8 dev and 12 test
  unsupported questions. Text is curated/synthetic and AI-assisted, not user traffic.
- Thresholds: maximum-probability and top-two-margin thresholds selected using
  dev data. Selection seeks high selective precision and rejection of dev OOD
  questions. Test labels are not used for fitting or threshold selection.
- Scope controls catch common explicit filters, forecasts, unavailable fields,
  and unsupported top-N variants. They do not guarantee that every unsupported
  request is rejected; the execution benchmark exposes incorrect accepted cases.

The data splits are explicit in `querylens/ai/data/intents.json`; tests reject
normalized duplicates across splits. They are developer-authored held-out splits,
not a blind external benchmark. Shared domain wording can make these results
more favorable than performance on real user language.

Reports include full-set accuracy/macro F1, a confusion matrix, accepted
coverage, accuracy on accepted predictions, and OOD rejection. The probability
is a calibrated classifier output, not a guarantee of answer correctness.

The serialized joblib model is generated by the application, protected by a
recorded checksum and training-data/library-version checks, and stored in an
ignored local folder. Only load model artifacts you generated and trust;
joblib is not an untrusted-file format.

## Local language-model inference

- Weights: Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF, Q4_K_M.
- Source: https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF
- Runtime: llama-cpp-python / llama.cpp, CPU-local, up to 8 threads.
- Context: 4,096 tokens; generation limit: 384 tokens; temperature 0; seed 42.
- Output: grammar-constrained JSON with SQL and a short explanation.
- Provenance: a new download writes `.querylens/models/model-manifest.json`
  with its resolved upstream revision, verified SHA-256, size, filename, and license.
  [`reports/model-manifest.json`](reports/model-manifest.json) preserves the
  exact provenance of the saved experiment.
- Setup downloads data; inference does not call any hosted provider.

This is quantized inference, not quantization research or language-model training.
The explanation can be inaccurate even when SQL is valid. Inspect the SQL and
business assumptions. CPU latency depends on hardware and prompt/output length.

The setup command resolves the publisher's current repository metadata before
downloading a revision-specific file. It does not guarantee that a later setup
downloads the same revision as the archived experiment. Compare the manifest
and checksum before presenting a rerun as reproduction of those exact weights.

## Retrieval

The retriever fits word TF-IDF unigrams/bigrams and uses cosine similarity to
rank business rules and SQL examples. It always includes the small schema.
Examples come only from the classifier training questions; dev/test questions
and SQL benchmark prompts are not indexed. This is sparse lexical retrieval,
not a pretrained neural embedding model or a vector database.

The default retrieval response contains three ranked business rules, both
modeled schemas, and three training examples with distinct intents. The index
contains 116 documents. The intent classifier predicts from the question text
alone; retrieval provides review context in intent/example modes. The retrieval
toggle changes the Qwen prompt in local generation mode.

## Generation evaluation

The execution benchmark contains twelve curated answerable questions and three
unsupported/write requests in `querylens/ai/data/sql_benchmark.json`. Some cases
require filters and top-N values outside the trained classifier's scope.

Four variants are compared: exact example lookup, trained intent routing,
local generation without retrieved context, and local generation with retrieved
context. Only the retrieval setting changes between the two LLM variants;
schema, model, decoding parameters, and core instructions are shared. All
variants face the same questions. This comparison intentionally exposes the
limited scope of the template-based baselines.

Correctness compares generated-query result values with reference-query results
on the same synthetic warehouse. Aliases are ignored; requested row ordering,
row/column counts, values, and numerical tolerances are checked. SQL validity
alone is not answer correctness. Automatic repair is disabled in the ablation
run, and unsupported-question refusals are reported separately. The report's
`refusals` field records pipeline rejection, including SQL-validation failures;
it is not a separate measurement of semantic refusal accuracy by the model.

Reports retain successes, failures, generated SQL, model traces, mean latency,
case counts, and Wilson confidence intervals. The small sample size and single
synthetic warehouse limit what these scores mean; they are not production or
cross-database performance estimates. Repeated model changes after looking at
this test set require a fresh untouched test set for a new unbiased claim.

## Reproduce

Install the project using the [README](README.md#quick-start). The final command
below additionally requires the optional llama.cpp runtime and GGUF weights:

```sh
python -m querylens --train-ml
python -m querylens --ai-eval --skip-llm
python -m querylens --ai-eval
```

Training saves its model/report under `.querylens/ai/`. Evaluation writes
`.querylens/reports/ai-evaluation.json`; a `--skip-llm` run includes only the two
inexpensive baselines and replaces that local file. The public host copies the
checked-in four-variant report at startup. The JSON files in `reports/` are
archived evidence; rerunning a command does not update them automatically.

The recorded classifier achieved 30/36 test accuracy, macro F1 0.8361, 27/36
accepted coverage, and 26/27 accepted accuracy; all 12 test unsupported questions
were rejected. Qwen execution accuracy was 5/12 without retrieval and 10/12 with
retrieval. See [the results guide](reports/README.md) for intervals and failures.

Primary implementation references:

- [scikit-learn text features](https://scikit-learn.org/stable/modules/feature_extraction.html)
- [scikit-learn probability calibration](https://scikit-learn.org/stable/modules/calibration.html)
- [llama-cpp-python](https://llama-cpp-python.readthedocs.io/en/latest/)
- [Qwen GGUF publisher](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF)

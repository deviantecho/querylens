# Known development regressions, version 0.5

This separate CPU-local run uses the twelve **known** questions on the original
fictional shop. It exercises query-dependent TF-IDF retrieval of schema, business
rules and training examples. It is a development check, not a new held-out test.
The larger public-data experiment instead toggles all uploaded business rules.

| TF-IDF context | Repair | Reference agreement | Repair invocations |
| --- | --- | --- | --- |
| Off | Off | 7/12 | 0 |
| Off | On | 7/12 | 2 |
| On | Off | 11/12 | 0 |
| On | On | 11/12 | 0 |

With retrieved context, both historical failures now match their reference:

- **Partner average net order value: 365.20.** The generated query applies
  Partner and completed-order filters before calculating numerator/denominator.
- **North-region completed orders: 517.** The generated query includes the
  customer join and both region/status filters.

Without context the incorrect Partner draft is blocked by the new conservative
check, and its repair does not produce an executable answer. Correct retrieved
drafts do not invoke repair. These outcomes do not support attributing the
retrieval improvement to automatic repair or claiming every failure is fixed.

The remaining retrieved-context failure asks for January revenue but filters
only `2025-01-01`, returning 1,826.98 instead of the month's 40,577.31. It is
valid SQL with incorrect business meaning, and repair is not invoked because
the current narrow checks do not detect that date-range mistake. All queries,
outputs, errors, timings and source checksum are retained in
[development-regressions-v05.json](development-regressions-v05.json).
The original 0.4 report remains unchanged. Do not combine this twelve-case
denominator with [the 180-answerable public-data run](BENCHMARK_V1.md), or claim
independent human review from either automated experiment.

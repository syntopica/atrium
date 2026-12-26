# Independent passage comparison

Use the offline environment and pinned local assets in [the benchmark protocol](../../docs/evaluations/local-memory-comparison-2026-10-21.md). Keep the entire run private. Only synthetic tests belong in the repository.

## Freeze questions before seeing retrieval results

An independent author prepares a JSON file with exactly two fields. Set `independent` to true only after checking that neither the existing tuning sets nor a backend's results informed the questions. This example shows the format.

```json
{"independent": true, "questions": ["When does the example cache expire?"]}
```

The runner rejects labels, blank questions, detected credentials and normalized duplicates within the new set or either historical split. This check cannot establish authorship or detect every paraphrase. Keep a separate provenance record. Use a new private output directory for each run.

```sh
python -m benchmarks.memory_compare.run --index "$INDEX" --evaluations "$EVALUATIONS" --fresh-questions "$QUESTIONS" --output "$RUN"
python -m benchmarks.memory_compare.blind pool "$RUN"
```

The first command freezes question text and vectors, runs all five systems on the same corpus and records calls without awarding credit. The pool verifies the input hashes, corpus parity and a complete set of calls for every question. It takes the first eight records per system, groups passages by normalized source, deduplicates identical passages within each source and shuffles questions, sources and passages. A failed call stays in the denominator.

## Blind review

Give an independent judge access only to a copy of `review.json` in an authorized private environment. Keep `crosswalk.json`, the result journal and all other artifacts away from the judge. The review sheet omits backend names, ranks, record IDs, paths and source metadata. Passage content itself may identify its origin.

For every passage, change only `answer_bearing` to `true` if that passage by itself answers the question, or `false` for partial, irrelevant or unsupported answers. Preserve the order, text and tickets. Save the marked copy separately. The original sheet stays unchanged.

```sh
python -m benchmarks.memory_compare.blind score "$RUN" "$MARKED_COPY"
python -m benchmarks.memory_compare.blind verify "$RUN" "$MARKED_COPY"
```

`blind_summary.json` reports passage rank within eight returned records and, separately, distinct-source rank when any pooled passage from that source answered. The latter can reward returning a related passage from a good source. The answerable subset includes only questions with a positive pooled judgment. It measures pool coverage, not answer availability across the full corpus. Both views include Hit@8, MRR, latency, failures and paired bootstrap differences. Verification recomputes them without rerunning retrieval.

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

## Compare retrieval policies inside Atrium

Use the same independent questions and historical exclusions as above. Before retrieving anything, prepare a second private JSON array in question order. Give every row a `workspace` matching an indexed project (null explicitly searches all history) and a boolean `negative`. Only mark a negative when an independent inventory establishes that the corpus cannot answer the question. Include both positive and negative questions. Keep both controls and question authorship records away from the judge. Reserve whole projects and include both languages, changed decisions, paraphrases and questions that depend on a second linked page.

```sh
python -m benchmarks.memory_compare.run --index "$INDEX" --evaluations "$EVALUATIONS" --fresh-questions "$QUESTIONS" --policy-controls "$CONTROLS" --policy-lane auto --output "$RUN"
python -m benchmarks.memory_compare.blind pool "$RUN"
python -m benchmarks.memory_compare.blind score "$RUN" "$MARKED_COPY"
python -m benchmarks.memory_compare.blind verify "$RUN" "$MARKED_COPY"
```

Use a new private directory per lane (`auto`, `words`, `dense`). This mode uses only Atrium. Six interleaved arms share the same frozen semantic corpus, scope, query, eight slots, 16,000 evidence characters and reranking time budget. Retrieval timing excludes the shared query embedding. Word mode needs only the cached reranker. The control applies production ranking. Diversity shares link traversal across roots and defers siblings after the first child. Reservation moves the next scored history result into the last slot only when repeated siblings occupy the end of the unique list within budget and no history is visible. It skips retired mentions and superseded rows. Abstention requires a completed rerank with a peak logit below zero. Budget caps each linked excerpt at 400 characters. Combined applies diversity, abstention and the excerpt cap. Older five-arm journals remain verifiable. These constants are experimental.

Review only the shuffled sheet. A shorter excerpt is judged separately. The summary distinguishes known-negative false positives, errors, incomplete reranks, intentional abstentions and evidence characters. An answer-bearing judgment on a known negative invalidates the run. Inspect paired passage losses, bootstrap intervals and p95 alongside the counts. No automatic rollout follows a score. Require the displaced answer to return without losing known answers on the fresh link set. Keep timeouts separate from abstentions. Use a held-out real workload before interpreting synthetic cases or changing production settings.

## Several passages may be necessary

For a separate exhaustive review, freeze acceptable sets of excerpt IDs before revealing results. Use [evidence_rank](evidence_rank.py) with the returned IDs and a list of sufficient sets. For example, `[{"a", "b"}, {"c"}]` means that a and b together suffice, as does c alone. A partial set earns no credit. Use exact judged excerpts, including clipping. Record negative controls independently. Report the reciprocal completion rank separately from single-passage MRR. See the [bounded project comparison](../../docs/evaluations/2026-12-28-retrieval-validation.md) for the distinction.

## Check reserved projects before scoring

For a project study, run this separate preflight on the private author inventory before opening results. Keep one row per question in study order. Assign a canonical project and a paraphrase family across languages. Quarantine uncertain assignments. Use the latest observation among the supporting sources for each row and list every source revision as a lowercase SHA-256 digest. For negatives, list the revisions defining the searched scope. An example row follows.

```json
{"split":"calibration","project":"blue","family":"cache expiry","observed":"2026-03-01T12:00:00Z","question":"When does the cache expire?","revisions":["aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"]}
```

Supply both calibration and validation rows. Combine all available earlier questions into a JSON array of strings. Keep the resulting digest in the private study record and compare it before scoring.

```python
import json
from pathlib import Path
from benchmarks.memory_compare.reserved_digest import reserved_digest

rows = json.loads(Path("reservation.json").read_text())
prior = json.loads(Path("prior.json").read_text())
print(reserved_digest(rows, prior))
```

The check requires calibration observations to precede every validation observation. It rejects shared projects, families or revisions across arms and normalized question repeats anywhere in the new inventory or against prior questions. It trusts the declared metadata. Independently review time ranges, aliases, paraphrases and historical revision overlap. Record missing historical inputs as incomplete coverage. This check leaves the blind runner's required historical files and separate judgment protocol in place.

## Replay a queue of context requests

Use the offline QueueReranker only in a local experiment. Give each active request its own wrapper around the resident model. The third argument returns an immutable snapshot of the absolute client deadlines of the requests behind it, in FIFO order. Drop withdrawn tickets. Keep the same monotonic clock for all timestamps.

```python
from benchmarks.memory_compare.queue_reranker import QueueReranker

worker = QueueReranker(model, client_deadline, waiting_deadlines)
scores = worker.score(query, [passage], original_rerank_deadline)
```

The existing scoring loop calls the wrapper for each passage. The first call anchors the start time. A waiter at position three gets a chance to run if the first two turns each use at most a third of the remaining window before that waiter's response margin. Apply this bound for every waiting position and take the earliest deadline, including the active request's own limits. This estimate omits embedding, handoff and native call overruns. It cannot guarantee that every request gets a score.

Pass `protected=20` to ignore the waiters until that many pairs are scored. The request's own deadlines still apply. The trial of this option protects only a request that found the worker free. A request that waited shares at once. [The trial](../../docs/evaluations/2026-12-29-protected-depth.md) rejected it for losing supported answers.

Run the deterministic checks with `uv run --extra server pytest -n0 -q tests/test_queue_budget.py tests/test_queue_reranker.py`. The late supporting passage illustrates why equal time alone cannot guarantee the same answers.

## Choose the window a reranker reads

`focused_window(tokenizer, query, text, room)` returns the part of a long passage that shares most words with the question. Use a tokenizer without truncation. Set `room` to the pair limit less the tokens of the question and the special tokens. No production code imports it. See the [calibration result](../../docs/evaluations/2026-12-29-focused-window.md). [On conversations](../../docs/evaluations/2026-12-29-window-conversations.md) it lowered more ranks than it raised, so it was rejected.

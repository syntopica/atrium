# What an interrupted search can tell us

28 December 2026. Follow-up to [the bilingual study](2026-12-28-retrieval-validation.md) at revision `1fbba81`. The ranking policy and score floor remain unchanged. The previous report and its dataset are frozen.

## Results

A read-only check repeated the 28 project-scoped questions against the local index. It used the admitted store, a fresh in-memory matrix of 132,235 vectors, a generation check before each query, warm local models, one inference thread, the default eight slots and a three-second rerank budget. Network access was disabled for the measuring process. Only aggregate counts and costs were collected.

| Observation | Previous run | Follow-up |
| --- | ---: | ---: |
| Incomplete reranks | 28/28 | 28/28 |
| Candidate records scored | 369/1,792 | 379/1,792 |
| Evidence records | 224 | 224 |
| Evidence characters | 277,202 | 278,485 |
| End-to-end p50 / p95, seconds | 4.24 / 5.37 | 5.09 / 6.29 |
| Total query CPU, seconds | 105.04 | 106.46 |
| Peak process RSS, GiB | 2.89 | 2.61 |

These were separate runs. Wall time was higher on the second run. Neither run controls for scheduling or other work on the host. Reranking alone took 3.129 s p50 and 3.307 s p95 in the follow-up. All 28 stops were deadlines. Three of the 379 scores came from identical texts. No semantic fallback or untrusted record was observed. The timer checks before native inference cannot interrupt a call already running. A faster dense stage does not establish an end-to-end speedup.

Applying the old gap rule to the **same 28 follow-up responses** flags 22 questions. The new rule counts all 28 as incomplete and flags none as gaps. This measures a reporting correction. The actual number of unanswered questions is unknown. The small inventory's relevance labels and negative controls do not transfer to the larger index. There is no new estimate of Hit@8, MRR or false positives from this check.

## Isolating dense retrieval

A paired synthetic microbenchmark used 132,000 rows of 384 dimensions, one thread, four warm-ups per version and 40 alternating measurements. Each observation paired the history and curated lookups, including live row validation. The control computed both matrix products. The candidate shared the product within one request when the vector's dtype, shape and bytes matched. All returned IDs and scores matched. These measurements exclude query embedding and reranking.

| Scope | Control p50 / p95, ms | Shared p50 / p95, ms | Median CPU, ms |
| --- | ---: | ---: | ---: |
| Project | 27.35 / 31.57 | 17.01 / 17.77 | 27.28 to 16.89 |
| Global | 25.55 / 27.93 | 18.22 / 21.42 | 25.30 to 18.20 |

## Failure cases and checks

- A duplicate beyond a model failure could return as an unscored candidate even when its twin had already scored below the floor. Scores now follow exact text across the remaining candidates in the same request. Source identities stay separate.
- A hosted question could outlive its deadline in the model queue or during response preparation. Expired waiters now withdraw without blocking the next turn. A late response records a timeout and allows client fallback. The tests exercise expiration during the matrix check and the final freshness check.
- An empty candidate pool produced a model warning. A clipped or interrupted request could instead claim no matches. The readers distinguish these outcomes and forward only allowed diagnostic fields. The gap report retains served counts and separates incomplete searches. A routine full top-k alone does not imply failure.

Run the regressions with the server extra installed.

```sh
uv run --extra server pytest -n0 -q tests/test_hosted_tools.py tests/test_hosted_deadline.py tests/test_hosted_diagnostics.py tests/test_inconclusive_gaps.py tests/test_rerank_outcomes.py tests/test_dense_reuse.py
```

The tests verify behavior and operation counts. Timing observations are machine-specific. The [next study](../superpowers/plans/2026-12-28-retrieval-next.md) needs interleaved full-path measurements and fresh judgments before any policy is promoted.

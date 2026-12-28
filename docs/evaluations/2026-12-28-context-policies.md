# Context policy pilot, 28 December 2026

**Decision.** Leave ranking defaults unchanged. A zero-logit abstention threshold removed one unsupported response with complete scoring. It missed two other negatives. With scoring interrupted, all three negatives still produced results. This is enough to justify keeping the experiment separate from production.

## Design

An independent author created a fictional greenhouse project with ten notes, five answerable questions and three questions whose answers were absent. Four questions were in English, four in Spanish. The questions included an exact sensor identifier, a paraphrase and a watering threshold near the end of a long note. None required private conversations. The synthetic historical exclusion controls in this pilot do not establish independence from a real evaluation corpus.

We ran the three lanes with local 384-dimensional EmbeddingGemma document and query vectors and the multilingual cross-encoder. Each query saw five arms in randomized order with an eight-result, 16,000-character ceiling. All used the same corpus and a warmed reranker. The first pass allowed the normal deadline. The second pass forced a timeout after the first scored pair in every request. This fault injection checks fallback behavior, not performance under a specific production load. There were 240 calls in total and no failed calls.

Two independent, blinded reviews covered 22 question/excerpt pairs in the first pass and 75 in the interrupted pass. Labels agreed on all 22 overlapping pairs. A passage was relevant only if it answered the question by itself. We transferred judgments by exact question and displayed text, then ran the blind score and verify commands separately for each lane and condition. Negative controls remained separate from the review sheets.

## Results

All five answerable questions had an answer in position one in every arm. That gives Hit@8 of 5/8 overall and 5/5 among the answerable questions. The same eight questions were reused across lanes, so the 240 calls do not represent 240 independent observations.

The [per-call measurements](2026-12-28-context-policies.csv) give the question topic, control label, result count, first answer-bearing rank, abstention, evidence length and retrieval time. An empty rank means no returned passage answered the question. A false positive here means a known negative retrieved at least one passage. We did not generate or score final answers.

| Complete rerank, all three lanes | Negatives with a result | Intentional abstentions | Words p95 ms | Dense p95 ms | Auto p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Control | 3/3 | 0 | 158 | 232 | 209 |
| Link diversity | 3/3 | 0 | 165 | 287 | 207 |
| Abstention | 2/3 | 1 | 158 | 229 | 286 |
| Link excerpt cap | 3/3 | 0 | 153 | 360 | 212 |
| Combined | 2/3 | 1 | 197 | 295 | 216 |

The question about the cost of the roof motor triggered abstention. The manufacturer of the sensors and the tomato variety remained false positives. Measurements exclude query embedding, transport and prompt processing. With eight samples per cell, p95 is illustrative only.

| Median retrieval time in ms | Words | Dense | Auto |
| --- | ---: | ---: | ---: |
| Complete, control | 114 | 209 | 192 |
| Complete, combined | 112 | 199 | 202 |
| Interrupted, control | 60 | 25 | 21 |
| Interrupted, combined | 34 | 25 | 20 |

| Total evidence characters over eight questions | Words | Dense | Auto |
| --- | ---: | ---: | ---: |
| Complete, control | 4,471 | 4,175 | 4,175 |
| Complete, combined | 4,164 | 3,868 | 3,868 |
| Interrupted, control | 11,485 | 12,444 | 12,488 |
| Interrupted, combined | 11,263 | 12,476 | 12,467 |

All 120 interrupted calls reported partial reranking. All arms returned evidence for 3/3 negatives with zero intentional abstentions. The extra cost of unscored candidates is material. The combined policy even used 32 more characters than control in interrupted dense mode. A separate [hub regression](../../tests/test_context_policy.py) recovers the scored answer in third place and preserves a second root. A [budget regression](../../tests/test_policy_trials.py) demonstrates how an excerpt cap can hide an answer at the end of a linked page.

## How to verify

Run the deterministic regressions without private data or a model download.

```sh
uv run --no-sync pytest -n0 -q tests/test_context_policy.py tests/test_policy_trials.py tests/test_blind_comparison.py tests/test_partial_rerank.py
```

For a new round follow the [blind protocol](../../benchmarks/memory_compare/README.md#compare-retrieval-policies-inside-atrium). Use fresh questions on reserved projects with both history and curated sources. Establish which questions are unanswerable independently. Compare losses on positive questions separately from false positives and verify link-dependent questions. The pilot has notes only. It cannot establish cross-project behavior, a service latency guarantee, or a gain on real conversations.

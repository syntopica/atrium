# What a three-second rerank misses

28 December 2026. Control revision 1141c59. **Keep the default ranking and confidence threshold.** The most promising experiment protects a single conversation when a note's extra links would otherwise take the remaining slots. A broader policy sometimes loses the only useful link. The [anonymous measurements](2026-12-28-retrieval-validation.csv) contain 420 timed calls and 2,100 score replays. The independent sample size is 28 questions.

## Evidence and limits

An independent author selected 29 short documentation excerpts and 13 Git history excerpts from two real software projects. Four passages from three pages had 9–13 outgoing targets. We prefixed each passage with its source date and encoded the selected page links as local wiki references. All systems saw the same dated text and references. Git messages occupied the synthesis lane in an isolated index, with no project filter. They stand in for historical evidence. They are not conversations.

The author saw the sources, not retrieval results or earlier evaluation questions. They wrote 14 Spanish and 14 English questions, including exact terms, paraphrases, ambiguous requests, changed decisions, temporal comparisons and missing facts. Five were absent **from this inventory only**. Twelve needed one passage and eleven needed two. Two isolated reviewers from the same model family independently judged the entire shuffled inventory against every question without systems, ranks, controls or Git paths. They agreed on the sufficient sets for all 28 questions and matched the frozen inventory. They saw the dates and prose, without the appended navigation syntax. No excerpt was clipped. This evaluates retrieval, not generated answers.

The normalized questions were unique. The historical 85/88 label files were absent on this machine. No earlier questions or scores were used. This is a new bounded study, without mechanical cross-split exclusion or proof that these projects were never present in tuning. Eight slots cover 19% of the corpus. Generalization, especially to private dialogue, remains open. Only anonymous measurements are published. The CSV includes shuffled passage numbers, required sets, peak logit and rerank times where applicable. Local index, peak RSS and stress checks are separate aggregate observations. Source and question input SHA-256 digests respectively:

```text
0ec044802a6bd5fc3ff11fd13354971549c2b72c4253cfd9f1c868b360e47c78
7a6b1e2e2ac695b83951f19a1c092cb0e5dfb45a1d833423a825eea355879bda
```

## Identical scoring budgets

We froze all 1,176 query-passage logits, then replayed five policies across auto, dense and words after 1, 4, 8, 16 or all available pairs. The final implementation reproduced all 2,100 rankings, scored prefixes, completion flags, token counts and decisions. Replay timings have no performance meaning. The hybrid results below count a hit when **every required passage** appears by that rank. RR uses the reciprocal of the last required rank, zero on a miss, averaged over 23 positives. FP counts negatives with any result out of five.

| Pairs | Policy | Hit@1 | Hit@3 | Hit@8 | Mean completion RR | Two passages /11 | FP | Evidence tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 42 | Control | 11 | 19 | 21 | .667 | 10 | 3 | 12,078 |
| 42 | Defer siblings | 11 | 20 | 22 | .688 | 10 | 3 | 11,413 |
| 42 | Reserve history | 11 | 19 | 21 | .667 | 10 | 3 | 12,068 |
| 42 | Peak at least zero | 6 | 12 | 12 | .391 | 6 | 0 | 6,108 |
| 4 | Control | 12 | 17 | 22 | .669 | 10 | 5 | 17,208 |
| 4 | Defer siblings | 12 | 18 | 22 | .684 | 10 | 5 | 16,903 |
| 4 | Reserve history | 12 | 17 | 23 | .675 | 11 | 5 | 17,149 |

- On complete hybrid reranking, strict single-passage Hit@8 and MRR improved from 11/12 and .917 to 12/12 and .944 with deferral. It recovered a direct result buried behind seven links. Among answerable questions Spanish stayed 11/11, English moved from 10/12 to 11/12, project A from 9/11 to 10/11 and B stayed 12/12. Semantic questions stayed 4/4, linked-page questions rose from 3/4 to 4/4, changed decisions and temporal questions each stayed 2/2. Linked-page questions can be solved by a direct hit.
- With four scores, both deferral and reservation rescued question 12. Deferral lost question 26, which needed a second passage available through a link in slot eight. Reservation kept it. Only a scored history candidate immediately following the same group of siblings can displace the final sibling. The first link remains, and duplicates are removed before counting slots. Superseded records and retirement mentions cannot claim the slot.
- Across all 15 lane and cutoff combinations, reservation lost no complete answer against its matched control. It gained one at hybrid 4 and 8 and words 8. These are repeated measurements of the same question. The exploratory paired 95% bootstrap interval for one win in 23 positives is 0 to +13.0 percentage points (10,000 resamples, seed 434). The experiment cannot rule out harm on new projects.
- A zero cutoff removed all three false positives under full scoring but also nine supported answers, including paraphrases. Under interruption it removed none. A negative and a supported result both had a peak near −0.24. Never interpret a partial pass as absence. Calibrate on other projects with more hard negatives before attempting to adjust the floor.
- The four-pair control recovered more complete sets than the fully scored control. A longer pass can eliminate a useful passage below the −0.8 floor or reorder links. The longer pass reduced false positives. Do not select a fixed cutoff from this same sample.

## Timed retrieval

Python 3.13.18, CPU, one thread per ONNX session, warmed EmbeddingGemma at 384 dimensions and the quantized multilingual cross-encoder. Each query saw shuffled arms, eight results and a 16,000-character ceiling. One shared query embedding per question was timed separately and charged to each semantic arm. Its median was 187 ms and p95 was 333 ms in the main round. No transport, model startup, final generation or prompt processing is included. CPU seconds, evidence characters and tokens sum 28 calls per row. Tokens use the untruncated EmbeddingGemma tokenizer without special tokens, not a billing estimate. p95 uses nearest rank. Host load varied and overlapped other local work.

| Reader | Complete sets /23 | Single MRR /12 | FP | p50 / p95 ms | CPU s | Chars | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hybrid, 3 s | 22 | 1.000 | 5 | 3247 / 3417 | 88.13 | 54,859 | 17,698 |
| Hybrid, defer siblings | 23 | 1.000 | 5 | 3260 / 3412 | 87.95 | 52,355 | 16,966 |
| Dense with rerank | 22 | .917 | 5 | 3285 / 3397 | 87.94 | 53,471 | 17,231 |
| Dense, defer siblings | 23 | .944 | 5 | 3256 / 3379 | 87.88 | 52,812 | 17,211 |
| Words with rerank | 16 | .667 | 3 | 2534 / 3103 | 48.47 | 33,071 | 10,687 |
| Hybrid without rerank | 12 | .542 | 5 | 200 / 341 | 5.58 | 57,416 | 18,376 |
| Hybrid, 100 ms | 16 | .736 | 5 | 370 / 480 | 9.93 | 55,378 | 17,720 |
| Mem0 OSS 2.2.1 | 22 | .958 | 5 | 192 / 337 | 5.44 | 59,640 | 18,524 |
| Chroma 1.5.9 | 21 | .958 | 5 | 190 / 334 | 5.37 | 58,658 | 18,080 |
| Exact cosine | 21 | .958 | 5 | 187 / 333 | 5.33 | 58,658 | 18,080 |

All 28 hybrid control reranks were partial. The median was 29 of 42 pairs. Reranking alone took 3062/3152 ms at a 3000 ms budget and 153/275 ms at 100 ms. A native pair already running can finish late. The control and diversity arms scored 802 and 797 pairs respectively, so their difference is not a clean ordering comparison. The complete JSON envelope consumed 86,862 versus 86,665 tokens, much less relative change than text alone. Shared process peak RSS was 2.37 GiB, including both vendor clients. Per-system memory was not isolated.

A separate paired rerun forced a timeout before pair five. Control and reservation reproduced their replay IDs in 28/28 calls each. Median/p95 was 809/1160 vs 768/1033 ms, CPU 19.76 vs 19.59 s, evidence 54,959 vs 54,826 characters and full JSON 85,849 vs 85,800 tokens. This run overlapped tests. Treat the timing difference as noise. Both returned evidence for all negatives.

The offline adapters verified 42 records per backend. Chroma cosine matched exact dense order 28/28. Mem0 used local Qdrant, frozen embeddings and infer=False. Its optional spaCy models were unavailable. The comparison excludes knowledge extraction, graph construction, hosted features and writes. Mem0 matched timed hybrid coverage with much lower retrieval cost. Atrium placed each single answer first and exposes source revisions, trust and explicit corrections. This does not establish a general winner. See the [source review](2026-12-28-retrieval-landscape.md) and [time review](2026-12-28-temporal.md).

## Real index and implementation checks

A separate read-only run used the same 28 prompts scoped to their projects against a local index. The saved matrix generation differed from the store. A fresh in-memory matrix of 132,235 vectors was built through the reader, without persisting it. Only counts and costs were collected. The small inventory's labels and negatives cannot be applied to this corpus.

- All 28 reranks were partial, scoring 369 of 1,792 candidates. Returned evidence included 88 history items and 58 linked items in 224 slots, 277,202 characters total. No semantic fallback or untrusted item appeared. Median/p95 was 4.24/5.37 s, CPU 105.04 s across queries and peak RSS 2.89 GiB including matrix construction in the peak RSS only.
- Only 29 candidates repeated exact text within their request. Reuse saved two scored pairs. No cache crosses requests. On a synthetic 16-pair stress test with eight distinct passages, the repeated 12-run alternating measurement fell from 405 to 204 ms median, with identical per-record scores. With 16 distinct texts it was 404 vs 406 ms. The first, noisier run measured 462 vs 228 ms and 486 vs 525 ms respectively. The stress result is an upper-bound example, not a typical speedup.
- The reranker checks the deadline before loading and before each pair. A malformed or non-finite score stops the pass and preserves the scored prefix. The new history reservation and temporal review are opt-in. No production service or historical record was changed.

## Verify the published counts

```sh
uv run --no-sync pytest -n0 -q tests/test_history_reservation.py tests/test_context_policy.py tests/test_rerank_reuse.py tests/test_policy_trials.py tests/test_evidence_rank.py tests/test_temporal_assertions.py
python3 - <<'PY'
import csv
with open("docs/evaluations/2026-12-28-retrieval-validation.csv") as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 2520
for row in rows:
    order = row["passage_order"].split()
    required = row["required_passages"].split()
    complete = required and set(required) <= set(order)
    rank = max(order.index(x) + 1 for x in required) if complete else 0
    assert rank == int(row["completion_rank"] or 0)
assert len({tuple(r[k] for k in ("run", "lane", "cap", "arm", "question")) for r in rows}) == len(rows)
for cap, arm, expected in [("42","control",(21,3)), ("42","zero",(12,0)), ("4","control",(22,5)), ("4","guard",(23,5))]:
    group = [r for r in rows if r["lane"] == "auto" and r["cap"] == cap and r["arm"] == arm]
    assert len(group) == 28
    assert (sum(bool(r["completion_rank"]) for r in group),
            sum(r["required"] == "0" and int(r["returned"]) > 0 for r in group)) == expected
PY
```

# Retrieval before applying feedback

31 December 2026. A local regression check of the unchanged retrieval engine at `397e4af` used the [independently judged bilingual study](2026-12-28-retrieval-validation.md). Both frozen input digests matched. The benchmark contains 42 dated passages and 28 questions. Twenty-three questions have a sufficient evidence set. The other five lack answers in this inventory.

## Results at ten positions

Each cell under Complete counts questions for which **all** required passages appeared. First MRR uses the first required passage and assigns zero on a miss. Empty counts the five absent questions for which retrieval returned nothing. An empty list alone does not establish whether an agent would abstain.

| Lane | Complete | First MRR | Empty | Partial reranks | Local p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hybrid | 21/23 | 0.957 | 1/5 | 16/28 | 4,447 ms |
| Dense | 21/23 | 0.957 | 2/5 | 13/28 | 3,454 ms |
| Words | 16/23 | 0.787 | 2/5 | 1/28 | 2,985 ms |

Pooling all three top tens covered 22 of 23 complete sets. The independent labels reveal one miss even in the pool. Hybrid and dense each completed all three history, two temporal and two changed-decision questions. Words completed one history question and all four temporal and changed-decision questions. These slices are small.

## Reproduction and limits

Use the private 28-question inventory and reconstruct the dated excerpts from the frozen Git selectors. Verify both digests before indexing. Insert one record per passage into an isolated SQLite store. Use its anonymous ID as the record and event ID, the ID plus `.md` as a note conversation, and `synthesis/` plus the ID for history. Join the date, text and space-separated wiki links to target IDs with newlines and strip outer whitespace. Leave title, workspace and authored_at unset. Embed all 42 texts with the default document embedder.

Open the isolated index with a fresh local refresh stamp. Run `context_from_index` sequentially in inventory order for auto, dense and words with limit 10, default character budget, shared query embedder and cross-encoder, four CPU threads and the normal three-second rerank budget. Check that no returned excerpt is truncated. Use the nearest-rank 95th percentile of wall time for the 28 calls per lane. The timestamp belongs to the test fixture alone.

An initial run without the fixture stamp marked every answer degraded. It returned the same complete and empty counts. The table uses the second run, which also recorded warning types. Some links were unresolved or ignored as unsafe in all three lanes. The local host also ran tests, and cold starts and varying rerank depth make the times unsuitable for a performance claim. The older eight-position study used different settings. The difference cannot be attributed to feedback.

Keep this set for regression. No prospective labels, independent later projects or production outcomes were used. Preserve the existing ranking until a separate held-out comparison clears the [feedback evaluation gates](../superpowers/specs/2026-12-30-retrieval-feedback.md).

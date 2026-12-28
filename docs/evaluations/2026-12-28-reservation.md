# A bilingual inventory for a future relevance study

The local inventory contains 200 questions about four versioned public project manuals. Each project contributes 25 English and 25 Spanish questions, including five negatives in each language. Two earlier projects form calibration and two later projects form validation. The source snapshots for calibration are from October and November 2026. Both validation snapshots are from December 28. No retrieval system has been scored on this set.

Three authors worked from the source texts without prior results. Two separate reviewers saw the manuals and independently shuffled questions without the authors' categories, spans or results. They marked one decisive line or absence from the corresponding manual. Both found a supporting line inside the proposed ranges on all 160 positives and marked the same 40 negatives absent. They chose the same line on 146 positives. These are model-based annotations from the same model family. One supporting line does not validate the sufficiency of every proposed multi-passage set.

| Author category | Count |
| --- | ---: |
| Exact | 39 |
| Semantic | 36 |
| Ambiguous | 21 |
| Multiple passages | 24 |
| Link | 17 |
| Correction | 12 |
| Time | 11 |
| Absent from the scoped manual | 40 |

These labels describe questions. The multi-passage cases use sections within one manual. A question about handling corrections cannot establish temporal reasoning. A link question may have a direct answer. Cross-document contradictions, link-only dependence and private conversations still need separate tests.

## What was checked

The [reservation preflight](../../benchmarks/memory_compare/README.md#check-reserved-projects-before-scoring) found 200 distinct normalized questions, no reuse of the earlier 28 questions and no overlap of declared projects, families or source digests between arms. No normalized source line of at least 60 original trimmed characters repeated across arms. No cross-arm pair reached a difflib SequenceMatcher ratio of 0.85 on normalized questions. Neither check rules out semantic overlap.

The original 85 and 88 question inventories were absent at their recorded locations on this host. Local filename search found neither. Recover both before claiming independence. Check translations, revision ancestry and paraphrases against those histories. Keep any disputed family out of both arms. Freeze any revised selection separately. Before a final evaluation, fix the candidate passage boundaries, alternatives, thresholds and scoring rules on calibration alone. Judge pooled passages without system identity or rank.

## Private evidence

The ignored study folder holds four author files, two review files and a manifest binding the Git revisions, source digests, prior inventory and ordered reservation. Keep them together. Recreate each review order by shuffling indices 0 through 49 with a new Python Random per project, seed 311 for the first reviewer and 517 for the second. Map the resulting votes to one-based source lines, with zero for absence. Verify each file against the manifest and these SHA-256 digests before reuse.

```text
manifest   5fae4c8fb6b3084e24740b43960f3962abec984b010937d12be0d6ef10e15518
review 1   a9b19d57bc40bd149d433af5d0b3b2da4f4fa46160fedb5ed9406259c6c40110
review 2   d33c7c26e1ca852900a5e927e5d8fc299d0072448946a00061dc5abcf9ac1deb
```

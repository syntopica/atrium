# Retrieval feedback and temporal corrections

A useful answer to a historical question may be obsolete today. Preserve the retrieval judgment separately from factual validity. An agent may nominate a stale result for review. Only a reviewed correction can replace evidence. Keep history reachable.

## First release

Use the local stdio adapter and its existing request_id, ordered query log and source_sha256. The caller passes the request ID, a rating and the returned record ID. Accept helpful, irrelevant and outdated for one returned revision, or missing without a record for an unsuccessful search. Outdated means suspected. A timeout is not a miss. Reject absent, expired, malformed or ambiguous evidence. Limit lookup to the current and preceding UTC daily log. Keep search working when logging fails.

The operator owns a private feedback directory configured by ATRIUM_FEEDBACK_DIR outside disposable state, archive and wiki. Opt in explicitly. One immutable event per request and target, with exact retries acknowledged and conflicting retries refused. Store schema version, UTC timestamp, request ID, agent provenance, rating, record ID, source revision and one-based rank. No question, excerpt, workspace path, free text or credentials. Existing query logs supply local context while retained. Events alone cannot reconstruct a benchmark. No automatic effect on retrieval or canonical content. Keep hosted tools unchanged until access, retention and deletion are tested.

## Subsequent releases

1. Measure the current hybrid baseline on independently judged current, historical, unanswerable and changed-fact queries. Pool lexical, dense and fused candidates with independent discoveries. Hold out later queries by project and source lineage. Never infer a negative from silence.
2. Extend collection to hosted clients with caller-bound receipts, explicit write permission and no server-side question logging. Support batches, independent missing evidence and pairwise preferences. Test isolation, removal and replay before deployment.
3. Review suspected stale claims at passage granularity with a replacement reference, effective date and verification provenance. Reuse existing supersession for whole records only. Compare current and historical answers and test reversal.
4. Generate private candidate cases from reviewed outcomes. Deduplicate correlated sessions. Separate retrieval quality from reasoning errors. Compare paired Recall@10, MRR, nDCG@10, stale-first rate, abstention and p95 by language, intent and project. Never train on held-out examples.
5. Shadow a bounded adjustment against unchanged fusion. Promote only after a positive paired confidence interval on the primary metric, no material slice regression, a predeclared latency budget and a tested rollback. Keep the dense lane separately available.

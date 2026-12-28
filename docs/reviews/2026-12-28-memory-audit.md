# Atrium memory audit, 28 December 2026

Revision reviewed: f873085. Keep the independent archive and the hybrid reader. Prioritize recoverability, output protection and the reader's ability to decline a weak match. A better embedding model would still leave the first two risks and the observed link ordering intact.

**Follow-up.** The findings below describe the audited revision. The [implementation record](../superpowers/plans/2026-12-28-memory-quality.md) covers subsequent changes to capture, retrieval, recovery checks, diagnostics and claim inspection. The [blind pilot](../evaluations/2026-12-28-context-policies.md) kept ranking defaults unchanged. With complete reranking, abstention removed one of three false positives on a synthetic corpus. With partial reranking it removed none.

## From capture to recall

| Step | What crosses the boundary | How to tell what failed |
| --- | --- | --- |
| Capture | Scribe exports supported clients, redacts and verifies the canonical archive. The source list limits new exports. | Compare the expected provider inventory and latest source event against each export. A successful notes refresh can coexist with a missing archive. See [operations](../operations.md). |
| Admission | [to_records](../../atrium/ingest/to_records.py) checks provenance, maps workspaces, filters machine prompts and tool traffic, and applies forgotten IDs. [Sweep](../../atrium/ingest/sweep_proven_archive.py) requires an authoritative manifest. | Reconcile source counts with admissions and rejection reasons. A missing event, rejected event and forgotten event need different remedies. |
| Distillation | The synthesis registry holds episode summaries and saved statements. The curated wiki is a separate human-reviewed source. Claims can be clustered and proposed for review. | Check for omitted episodes separately from unsupported claims. The [producer study](../studies/synthesis-producer-bench.md) used three episodes and found three fabrications in one configuration. That sample cannot establish a current error rate. |
| Index | SQLite indexes messages lexically. Notes and summaries qualify for 384-dimensional embeddings. Explicitly marked third-party sources stay out of automatic recall. | Verify origin at ingestion. Naming a folder sources alone does not set trust. See [origin tests](../../tests/test_third_party_origin.py). |
| Distribution | Archive replication and [hosted sync](../server.md) serve different purposes. Hosted sync publishes selected pages, decisions and summaries. A hosted statement awaits review before automatic recall. | Compare source generation, applied decisions, last successful upload and outstanding acknowledgements. A successful hosted query cannot prove full transcript coverage. |
| Retrieval | Search defaults to 70% lexical weight. [Context](../../atrium/context/context_hits.py) starts at 50% for history and 30% for curated notes, scopes history by workspace and searches curated material across projects. | Test exact names, paraphrases and similar names across projects separately. A project filter alone is unsuitable as an access control. |
| Assembly | [retrieve_context](../../atrium/context/retrieve_context.py) collects candidates, may fall back to words, reranks within a budget, expands indexed links and selects current evidence. Responses carry trust, source revision and dates. | Inspect route, warnings, truncation, supersession and the number of independent sources. A full answer can consist mainly of related links. |
| Correction and deletion | Supersession preserves history. Forget suppresses retrieval. Erasure starts upstream and continues through derived state. Holding back a previously uploaded page leaves the remote copy in place. | Verify explicit search, automatic context, hosted copies and replay after restore separately. See [recovery](../operations.md) and [hosted review](../server.md). |

## Findings in priority order

1. **High, output protection.** The current redact_sensitive_text left a synthetic seven-character alphanumeric value after DB_PASSWORD intact. Two nine-character controls were masked. This reproduces a known gap without testing real credentials. Add explicit-field tests at capture and at CLI, MCP text, structured output and prompt rendering. Keep negative controls for placeholders.
2. **High, recovery.** The disposable-index rule in [project guidance](../../AGENTS.md) does not describe the whole state directory. [Operations](../operations.md) identifies unique statements, aliases, decisions and registry data. [Server recovery](../server.md) documents a window before source acknowledgement. [Rebuilding the server index](../../tests/test_server_rebuild.py) from intact inputs cannot prove those inputs survived. Inventory unique inputs, restore them in isolation, verify statements and withdrawals, and deliberately omit one input to prove detection. No loss was observed.
3. **High, evidence displacement.** [merge_by_score](../../atrium/context/merge_by_score.py#L20-L30) filters ranked parents and immediately inserts every child of a selected note. A synthetic score-9 note followed by seven links pushed a score-8 conversation to ninth place. A live Spanish query returned six links in eight dense results. Try one child per parent in the first pass, fill unused slots later and measure questions that genuinely need a link.
4. **Reliability, unsupported answers.** The invented identifier below produced eight automatic results without a degradation warning. Processing health says little about relevance. Test a no-evidence outcome using independent positive and negative questions. Preserve the dense route for paraphrases. One control cannot calibrate a cutoff.
5. **Reliability, route and freshness.** The [status command](../../atrium/commands/run_status.py#L49) opens local SQLite. The [CLI](../../atrium/context/run_context_cli.py#L47-L94) can answer remotely first. On this client status reported a missing index while hosted context reported ready with null last refresh. Each of substring, limit 21 and max_chars 40001 independently routed locally and exited 1 with index unavailable. Expose active reader, age of applied source, available fallback and reason for changing route. Do not infer server age from local timestamps.
6. **Correctness, silent prefix.** The [hosted adapter](../../atrium/hosted/hosted_context_answer.py#L23-L52) sends the first 4,000 characters. A words request built from Atrium padded to 4,000 characters followed by tailmarker echoed all 4,010 characters without a query warning. Distinguish query clipping from evidence clipping. Test a decisive final clause at positions 4,000 and 4,001.

## Live probes

Nine sequential hosted CLI calls. Each cell gives wall seconds and linked items out of returned items. No private result text was retained in this report.

| Question | words | dense | auto |
| --- | --- | --- | --- |
| Atrium hosted sync | 5.27, 0/8 | 3.75, 2/8 | 5.33, 0/8 |
| Spanish question asking why Atrium chose the multilingual model | 5.19, 0/8 | 4.42, 6/8 | 5.33, 4/8 |
| zzqxv987231absenttoken | 4.99, 0/0 | 4.44, 7/8 | 4.91, 6/8 |

All three dense calls reported partial reranking. All three automatic calls reported a candidate limit. The empty words call also reported unavailable reranking. The first words response contained 16,000 evidence characters and 21,980 serialized bytes. Character limits exclude metadata. Measure full prompt tokens and latency together. These observations are single samples under uncontrolled load, with no causal attribution to the model, network or queue.

## Comparison with current public designs

These are capability comparisons from upstream documentation and source. Only the historical experiment below has shared-corpus measurements.

| System | Mechanism worth testing | Where Atrium has an advantage for this workload |
| --- | --- | --- |
| [Mem0](https://docs.mem0.ai/platform/features/memory-expiration) | Expiry dates remove temporary memories from ordinary search while preserving direct access. Try this for temporary incidents. | Explicit supersession connects a correction to its predecessor and keeps the original searchable. A timer alone cannot explain a change. |
| [Graphiti](https://github.com/getzep/graphiti/blob/main/graphiti_core/edges.py) and [Zep](https://help.getzep.com/v4/facts) | Separate when a fact applied from when it was learned or invalidated. Test time-bounded decisions before adopting graph infrastructure. | Exact transcript lookup works without successful entity extraction. Preserve that path for build errors and identifiers. |
| [Letta](https://docs.letta.com/v1-sdk/memory/memory-blocks) | Named read-only blocks keep a small set of invariants available even on a retrieval miss. | On-demand evidence avoids paying permanent context cost for infrequent details. Pin only reviewed, scoped rules with revision tracking. |
| [Hindsight](https://hindsight.ai/oss/developer/api/recall) | Observations can include supporting facts with a separate token budget and truncation signal. Apply this to supporting links and summary provenance. | Atrium already distinguishes human notes, synthesized material and explicitly searched third-party sources. Keep trust labels on supporting facts too. |
| [Chroma](https://docs.trychroma.com/docs/querying-collections/query-and-get) | Composable metadata and document filters make exact constraints easy to express. Test provider and date filters for investigation. | Atrium supplies archive admission, review, supersession and annotated context around retrieval. A database benchmark excludes that work. |

### What has actually been measured

[Local comparison, November run](../evaluations/local-memory-comparison-2026-10-21.md). Hit@8 means at least one fully labelled source in eight results. Values use all questions.

| Reader | Acceptance, 85 | Reused holdout, 88 | Median retrieval time |
| --- | ---: | ---: | ---: |
| Atrium reranked | 34.1% | 39.8% | 3,244–3,319 ms |
| Atrium fused | 21.2% | 34.1% | 208–242 ms |
| Mem0 OSS 2.2.1 | 16.5% | 35.2% | 332–393 ms |
| Chroma 1.5.9 | 14.1% | 34.1% | 2–4 ms |

Reranking bought 11 additional acceptance hits over fusion and five on the reused holdout. Against Mem0 the holdout difference was 4.5 percentage points with a 95% bootstrap interval from −2.3 to +11.4. The labels came from Atrium pools, both sets informed prior work, embeddings were shared and precomputed, and payloads differed. This evaluates known-source recovery, excluding capture, extraction, answer quality and hosted systems. It cannot establish a product winner.

## Next experiment and verification

Freeze fresh bilingual questions before tuning. Include exact identifiers, paraphrases, changed decisions, cross-project collisions, unanswerable prompts and cases requiring linked evidence. Pool candidates anonymously across readers, label supporting spans and obsolete claims, hold out whole projects, and compare paired outcomes at equal token and time budgets. Report Hit@8, first relevant rank, unsupported answers, stale claims, p50/p95 including embedding, and bytes of unique state restored. Block rollout on any synthetic secret disclosure, untrusted automatic injection or lost acknowledged statement.

Run from the checkout with installed dependencies. The suite passed 3,401 tests in 47.30 seconds. The status failure described above is an observation specific to this client.

```sh
uv run --no-sync pytest -q -p no:cacheprovider --tb=no
tadu doctor .
atrium status --json
```

For a configured test instance, inspect metadata only. Replace the query and lane with the table cases. Vary one bound at a time.

```sh
atrium context zzqxv987231absenttoken --project . --lane auto --json |
  python3 -c 'import json,sys,collections; d=json.load(sys.stdin); print(d["served_by"],d["warnings"],collections.Counter(x["via"] for x in d["evidence"]))'
```

Scope excludes direct provider transcripts, new production writes, live erasure or restore drills, a production load test and new third-party ingestion. The audit used retrieved project history for orientation, current code and local tests for behavior, and hosted reads for the observations above.

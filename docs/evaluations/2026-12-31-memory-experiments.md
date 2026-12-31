# Local passage inspection and task outcomes

These are the first two experiments from the [capability review](../studies/2026-12-31-memory-capabilities.md). Both run offline. Neither changes ranking or sends observations to a server.

## Inspect a known passage

Use only a trusted, idle, standalone fixture built from admitted data. The local operator must be authorized to inspect the full fixture, including excluded records. Keep inputs private. Never expose this tool through MCP. The inspector temporarily wraps two functions in its own process, so run it in a dedicated single-threaded interpreter.

```sh
uv run --extra server python -m benchmarks.inspector.replay /path/to/fixture.sqlite3 < case.json
```

Supply one JSON object. Use the SHA-256 of the entire frozen database and the exact source revision of the expected record. Offsets are zero-based, half-open character positions in redacted text. The example uses dummy digests.

```json
{"sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","query":"routing","workspace":null,"limit":8,"max_chars":1000,"passage":{"record_id":"history","revision":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","start":0,"end":3}}
```

The command runs the words lane with the default selection policy and no model. It prints one reason. A different digest, a sidecar journal, an unsupported configuration or a changed revision cannot establish a historical result. Use the [Python entry point](../../benchmarks/inspector/explain.py) to supply a matching reranker or another lane on a controlled fixture. The caller must pin the model, settings and index. A query journal alone cannot reproduce a past request.

| Result | Interpretation |
| --- | --- |
| missing_source | The record ID is absent from this snapshot. Earlier ingestion history is unknown. |
| excluded_by_scope | The role or workspace excludes the record. |
| absent_candidate | The record reached neither the direct nor linked candidate pool. |
| rerank_floor / parent_filtered | The score floor removed the direct hit or its parent. |
| link_displacement | Removing links while keeping the same slot and character limits recovers the record. |
| deduplicated | The record still disappears when all slots are available, including children of duplicate parents. |
| rank_cut | The record survives deduplication but falls beyond the selection budget. |
| excerpt_clipped | The selected excerpt omits some or all of the required interval. |
| included | The requested revision and interval are present. |
| unfinished / unknown | The search did not complete or the fixture cannot support a conclusion. |

## Compare task outcomes

```sh
uv run --extra server python -m benchmarks.outcomes.evaluate < benchmarks/outcomes/synthetic.jsonl
```

Use one JSON line per independent task, following the [synthetic examples](../../benchmarks/outcomes/synthetic.jsonl). Assign opaque task, project and session IDs. Predeclare a command or blinded rubric for fail, partial and pass. Randomize which arm runs first. Give both arms fresh sessions, identical starting state, tools and budget. Supply only the memory arm with the selected evidence. Record elapsed milliseconds and whether each arm acted on stale information. Mark verified only after independent checks. The evaluator trusts this attestation and cannot enforce experimental isolation.

Record actual use as used, unused or unknown. Score relevance separately and record citations independently. An unknown observation stays unknown. The report counts changes in ordered outcome, elapsed time and tasks with stale actions, grouped by language, project ordinal in first-seen order, first arm, use, citation and relevance. It rejects duplicate JSON fields, repeated tasks and reused sessions. It never credits individual records or authorizes promotion.

The four constructed controls yielded one win, one loss and two ties. A helpful memory accompanied a failure. An unused irrelevant memory accompanied a pass. These are fixture expectations. Real effects remain unmeasured.

## Regression check

```sh
uv run --extra server pytest -n0 -q tests/test_inspector_replay.py tests/test_passage_inspector.py tests/test_task_outcomes.py
```

The tests exercise the real selector, a frozen SQLite snapshot, synthetic reranking and interruption, unchanged evidence after replay, a single output label and contaminated task pairs.

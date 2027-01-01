# Search and context

Use the [agent guide](agents.md#choose-a-command) to choose a workflow and the [CLI reference](cli.md) to check exact arguments and stdin requirements.

Use `search` to inspect matches in a terminal. Use `context` when you need the sources and limits behind an answer. Both read the [index you selected](operations.md#where-state-lives).

## Choose a search mode

| Option for `search` | What it finds | Example use |
| --- | --- | --- |
| `--words` | Whole words in the text index | Find `WAL` without matching `wallpaper` |
| `--substring` | A fragment of at least three characters | Find `check` inside `checkout` |
| `--dense` | Notes and summaries with similar meaning | Find a description of an outage even if the note calls it a failure |
| No mode flag | Combined word and semantic results when both find matches | Look for a decision when you remember some of its wording |

To compare both text modes in the [quick start](../README.md#find-a-past-decision), replace the search line inside the parentheses with these two lines.

```sh
atrium search checkout --words
atrium search check --substring
```

Output shows the provider, date when known, score and search mode. Text previews stop at 200 characters. The source hash and conversation ID or note path stop at 12. Scores describe ranking within a search. They do not measure whether a statement is true.

The two text modes work without models. The `embed` command adds missing vectors in batches. Rerunning it keeps completed batches. Only curated notes and synthesis records, including saved decisions, qualify. Raw messages and third-party material stay in the text index. Default search can load the embedding model even on an index without vectors.

Atrium downloads missing model files from Hugging Face and runs inference locally. The embedder uses the quantized ONNX version of `embeddinggemma-300m`, 384 dimensions and CPU execution. On first load it writes `model_quantized.lookup.onnx` beside the cached model: the same weights and the same vectors, but only the token rows a text uses are dequantized. The download is not changed, and the file is rebuilt if you delete it. If the cache is read-only and the file is missing, the download loads as it is and each run uses about 768 MB more memory. The dense search scans vectors directly. There is no separate approximate vector index. The design targeted tens of thousands of vectors. As the collection grows, the scan costs more.

## Get evidence for a project

Run this from a Git repository with indexed history to find the sources behind a checkout decision.

```sh
atrium context checkout --project . --lane words --json
```

The local MCP equivalent is `atrium_context` with `query` set to `checkout`, `project` set to the repository directory and `lane` set to `words`. Prefer an absolute directory for MCP. Its working directory may differ from your terminal's. MCP keeps loaded models in memory between requests.

The history pass uses the enclosing repository and recognizes linked worktrees. It never silently widens a project query to other repositories. Omit the project to search across history. The curated pass searches notes across the selected index because notes have no workspace. A project filter on plain `search` would leave those notes out. Keep unrelated confidential notes in separate indexes.

Context can rerank results with a second local model, even in word mode. If it cannot load that model, check `warnings` for `rerank_unavailable_fused_order`. For a model-free lookup use `search` with `--words`. Context can also fall back to words separately for history or notes when that group lacks vectors.

### Read the response

- `schemaVersion` is 1. Check `index_status`, `degraded`, `warnings`, `scope`, `route` and `freshness` before using `evidence`. An unavailable index and an empty result call for different actions.
- Each item includes `record_id`, `source_sha256`, role, trust, date information and a truncation flag. An indexed `note_path` identifies the version you searched. A later edit can change the file. Check the live system before reporting that a delivery, deployment or payment succeeded. The response carries `requires_live_verification`.
- `steps` reports each pass and its wall time in `ms`. `elapsed_ms` covers the request. `served_by` distinguishes `hosted`, `service`, `service_timeout` and `in_process`. A stalled local service can return `context_service_timeout` instead of starting another slow scan.
- `--limit` accepts 1 to 50 records and defaults to 8. `--max-chars` accepts 1 to 100,000 characters and defaults to 16,000. These budgets cover deduplicated evidence and its text. JSON metadata costs extra.
- Each initial pass returns up to four times the record limit for further ranking. Atrium follows one hop of indexed Markdown or wiki links within a provider, from at most `limit` curated roots and up to 50 links per root. It reports truncation at the bounds. Following links never opens arbitrary files, fetches URLs, reads credentials or runs code. Check unresolved references separately at the source.

### Prepare an older index

New writable stores include the required indexes. If context reports `context_indexes_missing_run_prepare_context`, prepare the selected store once.

```sh
atrium prepare-context --json
```

This prepares three secondary indexes and checks that the record count stayed the same. It can take several minutes on a large store. To select a specific file, put the global `--index` option before the subcommand. Context reads never prepare the database themselves. They do write separate usage logs.

## Rate local context evidence

Set `ATRIUM_FEEDBACK_DIR` in the local stdio server environment to an absolute path outside Atrium state, the conversation archive and the entire wiki data instance. Use a dedicated directory on a local filesystem supporting hard links. Atrium creates it with mode `0700` and refuses shared directories. Unset the variable and restart the server to disable writes. Retrieval works independently of this setting.

Call `atrium_feedback` with the `request_id` from `atrium_context`, a returned `record_id` and a rating of `helpful`, `irrelevant` or `outdated`. To flag missing evidence after a completed search, send `missing` and omit `record_id`. Timeouts do not qualify. Only requests in today's or yesterday's UTC query log can be rated. A record needs a logged source revision.

The first rating per request and target returns `recorded`. An identical retry returns `duplicate`. Conflicts leave the original intact. Each private JSON file contains a schema version, UTC timestamp, request ID, agent provenance, rating, record ID, source revision and rank. The last three fields are null for a miss. Questions remain in the separate query logs for as long as those logs are retained. The operator retains or deletes feedback files independently. They have no automatic expiry. Feedback never changes ranking or edits evidence. An outdated rating records a suspicion for review.

### Observe citations in Codex

To opt in, set both `ATRIUM_FEEDBACK_DIR` and `ATRIUM_OBSERVE_CITATIONS=1` for the packaged hooks. Install this version of Atrium with `atrium-cited` on the hook's PATH and use the same local state as the MCP server. Use a private feedback directory and keep its `citations` subdirectory private. Neither directory may be a symlink.

The turn tally matches standalone `brain/…md` references in the final answer against structured local `atrium_context` results marked as curated notes. A path associated with multiple requests or records is skipped. Shell output, text-only results, hosted responses and transcripts cannot supply targets. The existing usage notice counts more broadly and remains available if recording fails.

At Stop, the hook sends up to 50 request and record ID pairs on stdin. The recorder checks local query logs for the returned record, rank and revision. The logs omit note paths, so the hook alone matches the citation. A missing recorder, expired log entry or two-second recorder timeout can leave observations incomplete. No question, answer, note path or excerpt is sent as feedback.

A `cited` observation records usage only. It can coexist with any explicit rating, including `irrelevant`. Review observations separately under category `citation` with the following command.

```sh
uv run --extra server python -m atrium.feedback.review "$ATRIUM_FEEDBACK_DIR/citations"
```

## Hosted feedback

Set `ATRIUM_FEEDBACK_DIR` to an absolute, owner-only directory outside the server data, archive and wiki before starting the server. Issue a separate key per caller with `--allow read --allow feedback`. Only these callers receive a random `request_id` from `context`. Each app keeps at most 1,024 receipts in memory. A receipt expires after 30 minutes and works only with the issuing key on that app. Eviction or restart invalidates it sooner. Neither the receipt nor the event stores the question or excerpts.

At task end, call `feedback(request_id, items)` with 1 to 20 observed judgments. Skip unused results and uncertain outcomes. Each item takes a `rating` and the following fields.

- Use `helpful`, `irrelevant` or `outdated` with a returned `record_id`.
- Use `preferred` with the preferred `record_id` and another returned `over_record_id`. The server binds both ranks and revisions from the receipt.
- Use `missing` after a complete retrieval. Optionally supply both `found_record_id` and `found_source_sha256` for independently discovered evidence. These claims remain unverified. Record IDs are 64 lowercase hexadecimal digits. Revisions are 64 for source digests or 32 for synthesis job keys.

The server checks the whole batch before writing. The `statuses` array follows input order. The first event for each target wins, including a single miss per request and a preference keyed by its preferred record. Exact retries return `duplicate`, changes return `conflict`, and new events return `recorded`. A storage failure can leave earlier items saved. Retry with the same receipt and items.

Revoke the key to stop further submissions from that caller. To disable collection, unset the variable and restart. Events remain until the operator deletes the private JSON files. Set a retention period and include backups in the deletion policy. Stop the service before deletion to drain writes and invalidate receipts that could recreate an event on retry. Access logs have their own retention policy.

## Keep a decision

Select an instance or explicitly set `ATRIUM_STATE`. The `remember` command refuses the implicit fallback registry. Pass `--project` a directory in a Git repository and send one JSON object on standard input. The local MCP tool `atrium_remember` takes the same fields plus `project`.

```json
{
  "title": "Checkout retries",
  "summary": "Check the payment ID before retrying a timed-out order.",
  "facts": ["The first charge can succeed even if its response is lost."],
  "open_ends": ["Check whether the payment service supports idempotency keys."]
}
```

Only `title` and `summary` are required in the JSON. Atrium redacts recognized secrets and writes a statement to its own group in the synthesis registry. Repeating the same statement with the same replacement targets in the same project reuses the record. It then tries to index and embed it. Check `searchable_now`. A busy index or a missing index with an existing registry can delay search until the next synthesis import.

Repeat `--supersedes` with episode record IDs from context, or pass `supersedes` as a list through MCP. The episodes stay searchable as history. Context ranks them after current evidence and marks them with `superseded_by`. Prompt hooks can show the date of the correction.

## Find gaps

CLI and local MCP context calls try to append a line to `<state>/synthesis/queries/<UTC day>.jsonl`. It includes the redacted question, workspace, timing, warnings and evidence IDs, scores and modes. It omits evidence text. Other local usage entries under `lane-usage/` contain a timestamp, entry point and search mode.

```sh
atrium gaps --days 14
```

The report lists unanswered questions, most frequent first, and the records served most often. A completed search with no evidence or a best reranked score below zero can count as a gap. An unavailable index cannot. Use repeated gaps to decide which note to write next.

Check `incomplete_retrievals` before drawing conclusions. A cut-off query, exhausted lexical budget, dropped stale vectors, lexical fallback or interrupted rerank can hide an answer. These requests still count toward records served but do not produce gaps. A full candidate list alone is routine. For details see [retrieval diagnostics](monitoring.md#diagnose-incomplete-retrieval).

## Why the rankings differ

An earlier substring-only system returned nine false matches starting with `wall` for `WAL`. The exact hit ranked seventh. Atrium keeps the two text modes separate.

Default search combines ranks with weighted reciprocal rank fusion, using 70% words, 30% dense and a constant of 60. The weights came from five-fold cross-validation. If one list is empty, the other stands alone. Combining lists can bury useful semantic matches when the question shares no informative words with the answer. That is why you can ask for dense results separately.

Context uses different weights before reranking. Words get 50% for history and 30% for curated notes. In one historical measurement on a full index on 2026-10-04, ten word-mode context queries stayed below 2 seconds and 50 MB. Automatic mode took 1.1 to 7.1 seconds and 1.6 GB. These figures predate later changes to reranking. Measure your own workload.

## Development

For a PATH install from Git, uv also accepts the project source `git+https://github.com/syntopica/atrium.git`. Select the `mcp` extra for a client that starts the stdio server. Keep a checkout for the example files and plugin manifests.

The checkout pins Python 3.14 in `.python-version` for uv runs. Keep the pin in deployed checkouts. A newer system Python can lack an ONNX Runtime wheel and stop MCP startup. See [the project configuration](../pyproject.toml) for the runtime, extras and quality dependencies.

Use pytest for the suite and Ruff for lint and format checks. The [quality workflow](../.github/workflows/quality.yml) installs all extras and groups from the lockfile. [The project guidance](../AGENTS.md) records the measurements behind the model and search choices. Repeat those measurements before changing them.
When no local index is available, run `uv run --extra server python -m benchmarks.schema_gate` from the checkout. It runs the pinned database gate on a temporary copy of the SQL resources and baseline with a fresh, empty Atrium schema. This checks compatibility with the current schema. Checks that depend on table size or real data distributions still need a populated index. The temporary directory is removed on exit.

[The context protocol test](../tests/test_context_protocol.py) needs the MCP extra and quality group. It runs the CLI and a fresh MCP process against synthetic project history, a note without a workspace and a linked runbook. It checks provenance and the text budget, and excludes unrelated history and third-party instructions. See [agent integration checks](agents.md#integration-checks) for the hook tests.

## Trace a screened claim

A page proposal lists the candidate ID. Inspect its evidence locally in the same instance that produced the candidate ledger. The command needs that ledger, the synthesis registry and an admitted index. A hosted reader alone cannot check the original events.

```sh
atrium curate-evidence "$CANDIDATE_ID"
atrium curate-evidence "$CANDIDATE_ID" --as-of 2026-12-01T00:00:00Z
```

The report exposes identifiers and positions only. Each screened phrase has a digest. The job key pins the synthesis revision, and the zero-based fact index locates the phrase in the chosen job. A verbatim match additionally requires an admitted user or assistant event in that episode at the recorded archive revision. Its character span in indexed text includes the start and excludes the end. A literal occurrence can still be a quotation, a hypothesis or a denial. Review the context before accepting it.

A paraphrase can have a traceable synthesis with no verbatim support. Missing, changed and legacy sources have separate statuses. For `rescreen_required`, regenerate the derived candidate ledger with `atrium curate-screen` on the source instance. Exit zero means inspection completed, including reports of missing evidence.

The optional timestamp compares the observation and the latest explicit correction retained by this index. At the correction instant the earlier record is superseded. Before that instant an older correction may already have existed. Unknown dates remain unknown. The report describes today's evidence relative to the supplied instant. It neither reconstructs deleted history nor infers real-world validity from a sighting. It never writes a wiki page.

## Review private feedback offline

```sh
uv run --extra server python -m atrium.feedback.review "$ATRIUM_FEEDBACK_DIR"
uv run --extra server python -m atrium.feedback.review "$ATRIUM_FEEDBACK_DIR" --decisions "$ATRIUM_FEEDBACK_DIR/reviews.jsonl" --as-of 2026-02-01
```

Keep stdout private. Each local or hosted event produces one JSON line with its structured fields, a category and a list of active corrections. Helpful and irrelevant votes concern relevance. A preferred pair is a preference. A missing result is a miss or an unverified discovery if a reference was supplied. Outdated votes flag possible staleness. Repeated votes stay separate and never establish a correction. The command reads the original request-target JSON filenames and ignores non-JSON files. Discard partial output on a nonzero exit.

To investigate repeated reports, run the private review with these filters.

```sh
uv run --extra server python -m atrium.feedback.review "$ATRIUM_FEEDBACK_DIR" --stale
uv run --extra server python -m atrium.feedback.review "$ATRIUM_FEEDBACK_DIR" --revision "$RECORD_ID" "$SOURCE_SHA256"
```

By default the command streams individual events. With `--stale` it reads the whole directory before emitting one row per flagged record and revision, ordered by descending flag count and then by the two identifiers. Each row contains the original outdated events in `flags` and counts of outdated, helpful and irrelevant votes in `ratings`. Absent counts are zero. A helpful vote may concern a different passage or question. Even repeated reports can come from the same caller. Corrections stay attached to their own flags and never hide other reports.

Use `--revision` alone to see all primary votes for that exact pair or combine it with `--stale` to isolate one group. Preference alternatives and unverified discoveries are secondary references. Both modes validate all event files. Neither reads questions or passage text. This adapts the [searchable feedback idea from icm](studies/2026-12-31-memory-capabilities.md) to exact identifiers.

To check whether the flagged versions and their active replacements are still available locally, use the following command.

```sh
uv run --extra server python -m atrium.feedback.review "$ATRIUM_FEEDBACK_DIR" --stale --check-index --decisions "$ATRIUM_FEEDBACK_DIR/reviews.jsonl"
```

Omit `--decisions` if you have no ledger. The check reads only revision and role metadata from one read-only snapshot of the configured local index. Set `ATRIUM_STATE` to select another state directory. Each group gains `local_revision` and each active correction gains `local_replacement`. Status `exact` includes the source's trust classification, `different` means the same record now has another revision, and `absent` means the record is missing locally. A local index can lag the hosted service. Even an exact match leaves passage boundaries and factual accuracy for the operator to verify. Third-party sources remain untrusted. An unavailable or inadmissible index fails the check before any rows are printed. Without `--check-index` the review stays independent of the index.

An operator checks the original passage and replacement against their exact revisions, then appends one object per line to a private JSONL file. Use only these fields.

| Field | Value |
| --- | --- |
| `request_id`, `record_id`, `source_sha256` | Copy from the outdated event. |
| `start`, `end` | Zero-based character offsets in the original revision, end exclusive. |
| `replacement_record_id`, `replacement_source_sha256` | Verified replacement record and revision. Record IDs have 64 lowercase hex digits. Revisions have 32 or 64. |
| `verified_by` | `operator` |
| `action` | `replace` or `withdraw` |
| `effective_date` | First applicable UTC calendar day, YYYY-MM-DD. |

To reverse a correction, append the same fields with `withdraw` and a later effective date. Withdraw before replacing the same passage again. Dates must increase for each passage on each event. The optional `--as-of` date selects which corrections apply, defaulting to today in UTC. All observations remain visible, even for an earlier date. By default the tool checks references against the feedback directory only. It never fetches passage text, edits the input, changes ranking or supersedes a record.

## Experimental local reads

### Find incoming links

Use `atrium backlinks` before revising a decision to see which notes may need review. Start with the `record_id` and `source_sha256` of a curated destination from local context. Set `DEST_ID` and `DEST_REV` to those values. Choose an indexed source directory such as `docs`, including its nested notes. Use the indexed relative path without a trailing slash. This command requires a local index.

```sh
atrium backlinks "$DEST_ID" "$DEST_REV" --directory docs
```

Each entry in `backlinks` identifies a citing chunk by `path`, `record_id` and `revision`. A link points to the destination note as a whole. Multiple references in one chunk count once. A reference can disagree with the destination. Read it before drawing a conclusion.

Set `PAGE` to the page you selected, starting at 1. Set `SRC_ID` and `SRC_REV` to the entry's ID and revision. This returns up to 2,000 characters of redacted evidence after checking both revisions and resolving the link again.

```sh
atrium backlinks "$DEST_ID" "$DEST_REV" --directory docs --page "$PAGE" --source "$SRC_ID" "$SRC_REV"
```

Follow `next_page` even when the current menu is empty. Each page inspects 256 source chunks. Narrow the directory if `incomplete_backlink_search` indicates unsafe paths or more than 64 pages. A `link_limit_reached` warning means a chunk had more than 50 link matches. Check that note collection separately. If a selection returns `local_evidence_unavailable`, check the local index, refresh the destination citation and list the menu again. A new relative path can redirect an existing link even when both endpoint revisions still match.

The [forward resolver](evaluations/2026-12-31-local-reads.md#follow-one-curated-link) determines which Markdown and wiki links qualify. Only curated notes in the same provider count. Self-links, unlinked mentions and third-party sources do not count. Code fences spanning multiple chunks can still produce spurious matches. No ranking or index changes occur.

Local Markdown links such as `[setup](guide.md?ref=course#steps)` resolve to `guide.md` in retrieval, `follow` and `backlinks`. A trailing slash in a Markdown path selects the directory index. For example, `[setup](guide/#steps)` looks for `guide/index.md`, while `[overview](guide)` looks for `guide.md`. If the directory only has a README, link to that file explicitly. The original link stays in the source passage. For a literal question mark in a filename, use `%3F` in Markdown. Wiki links retain literal question marks. Query-only links have no destination. If a link is missing, verify the relative path and indexed provider first.

### Suggest dependencies for review

Use the destination selectors and source directory from [incoming links](#find-incoming-links). Add `--suggest` when preparing a correction review. The command keeps all ordinary backlinks and adds a separate `suggestions` list without source text.

```sh
atrium backlinks "$DEST_ID" "$DEST_REV" --directory docs --suggest
```

Each suggestion identifies the source chunk with `record_id` and `revision`, repeats the destination selector and sets `reviewed` to false. Its `spans` list gives half-open character offsets in the redacted source chunk. The `reason` describes the wording that triggered the suggestion.

| Reason | Example wording |
| --- | --- |
| `requires` | `Release requires [[approval]].` |
| `setup_instruction` | `Siga la [configuración](guide.md?ref=course).` |
| `depends_on` | `El envío depende de [[aprobación]].` |
| `based_on` | `The rule is based on [[policy]].` |
| `reported_finding` | `El [[estudio]] midió 2.5 segundos.` |
| `evidence_citation` | `The test reproduced the error ([evidence](audit.md)).` |
| `measurement_source` | `La mediana fue de 3 ms ([tabla](results.md)).` |

Setup hints can follow an introduction such as `Before running the demo, complete the [setup](install.md).` or `Para empezar, sigue las [instrucciones de configuración](install.md).` For these introductions the range starts at the action verb. In `After [installing the SDK](sdk/), run the demo.` and `Después de [instalar el SDK](sdk/), ejecuta el ejemplo.`, the range includes the time clause through the closing parenthesis. Check the following action before treating the installation as required. Read the preceding clause for scope, especially when it links to a different notebook. A missing hint can still hide a prerequisite. Inspect the remaining backlinks manually. See the [full lesson replay](evaluations/2026-12-31-local-reads.md#full-lesson-replay) for measured coverage.

Use the suggestion's source selectors and the same page number to recheck the link. Inspect `evidence[0].text` at each range from `start` inclusive to `end` exclusive. If a revision or path changed, request a fresh menu.

```sh
atrium backlinks "$DEST_ID" "$DEST_REV" --directory docs --page "$PAGE" --suggest --source "$SRC_ID" "$SRC_REV"
```

Check which passage in the destination actually supports the statement, whether another source suffices, and when each passage applied. Only then add the reviewed spans and dates to the [support inventory](evaluations/2026-12-31-temporal-replay.md#local-support-review). The command never marks a claim supported or writes an inventory.

Requirements can wrap before a verb such as `needs` or `necesita`. Parenthesized Markdown citations look for evidence labels or a table label next to a measurement cue such as a median or a size in MB. These rules look back up to 400 characters and three line breaks within a paragraph. Check the original table for the units and comparison group.

The rules can miss paraphrases, other line breaks, unsupported languages and links beyond the scan limit. Quoted examples or code split across chunks can still trigger suggestions. An empty list means no pattern matched on this page. Check all remaining pages and read other backlinks when coverage matters.

### Discover reviewed project topics

Use the indexed directory name without a trailing slash. The catalog groups active project reviews by kind and exact topic within each page. It returns paths, IDs and revisions without evidence text. Multiple notes remain separate even when their topics match. Review the alternatives before choosing one. Global preferences are available only by direct lookup.

```sh
atrium topics --project . --directory reviews
atrium topics --project . --directory reviews --page 2
atrium reviewed preference format --project . --note reviews/format.md --revision "$REVISION"
```

Set `REVISION` to the selected `review_revision`. The optional pin rejects a changed note before returning any evidence. The reader still checks current eligibility and every citation. A pin cannot freeze expiry or reconstruct an earlier index.

### Find a reviewed procedure by a past failure

Run the command below and type one non-sensitive phrase followed by Enter. Use an indexed directory of [reviewed procedure notes](evaluations/2026-12-31-local-reads.md#read-a-reviewed-topic). Omit the trailing slash. The directory includes nested notes.

```sh
atrium mistakes --project . --directory reviews
```

For example, enter `mail routing` to find procedures whose cited failure contains that phrase. Search reads one line of up to 500 characters from stdin, ignores case and collapses whitespace. Only the redacted failure interval is searched. Every citation, including an optional stop condition, must pass the same checks as a direct read. The command uses the local index and never reads the feedback journal or creates embeddings.

When a path or identifier varies between messages, supply stable fragments with `--all-lines`. Every line must occur in the same cited failure, in any order. The command reads until EOF and rejects blank lines or more than 500 characters including internal line breaks.

```sh
printf '%s\n' 'thread/start' 'os error 2' | atrium mistakes --project . --directory reviews --all-lines
```

Each match supplies a note path, topic, review ID and revision. Select a match and inspect the full procedure with its topic and path. Pin the revision you selected with `--revision`. Multiple matches remain separate. Their frequency carries no weight.

```sh
atrium reviewed procedure delivery --project . --note reviews/sub/mail.md --revision "$REVISION"
```

Both discovery commands check 256 indexed note chunks per page in path order. Pass the returned `next_page` as `--page` and repeat the same query. Each request opens a fresh snapshot. Restart if the directory changes. After page 64, narrow the directory. The warning `incomplete_review_search` means a larger directory, fragmented note, malformed review or invalid citation prevented complete inspection. Narrow the directory or check the source. Conflicting entries in one note, inactive reviews and reviews belonging to other projects cannot produce a match. An empty list covers only eligible reviewed evidence in the selected directory.

Use [reviewed topics and direct links](evaluations/2026-12-31-local-reads.md) for explicit local preference, procedure and link reads. These commands do not change ordinary context retrieval.

Use [local support review](evaluations/2026-12-31-temporal-replay.md#local-support-review) to inspect dated evidence and preview the downstream effects of a correction without applying it.

For multiple claims, use the [correction review plan](evaluations/2026-12-31-temporal-replay.md#prioritize-a-proposed-correction) to prioritize checks. The plan considers only labels in your inventory. Use [backlinks](#find-incoming-links) to discover additional references before deciding which dependencies to include.

The optional local [context-plus command](evaluations/2026-12-31-local-reads.md#keep-the-linked-page-and-inspect-displaced-history) keeps the original evidence and allows one separately budgeted conversation when sibling links occupy the last slots.

## Keep retired tools searchable

Set `ATRIUM_RANK_RETIRED_LEDGER` to the absolute resolved path of one instance's forget ledger on each ingest, sync and serving process. This treats automatic version 1 retirement exclusions as ranking hints and stops new automatic retirement exclusions. Manual exclusions, harness echoes, unknown event formats and privacy filters still apply. The ledger stays intact. Unset the variable to restore its original interpretation. Refresh the index and synchronize after either change.

For a general context request, an older record mentioning a retired tool moves behind current evidence. When the best matching line is independent of every retired term, context can cite that line at its original rank using redacted text offsets. Asking for the tool by name keeps its history visible with retirement metadata. This uses existing records without generating summaries.

When one record mentions several retired tools, naming any of them (including an alias) preserves its historical rank. Otherwise, a single outdated mention is enough to move the record down unless an independent passage matches. Each result keeps one `retired` label, prioritizing the requested tool and then outdated mentions. The response lists all applicable retirements and their replacements.

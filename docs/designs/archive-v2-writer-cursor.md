# Archive v2: what Atrium persists so ingest reads only the pending slice

Design snapshot: 2026-12-08. A design, not code: nothing here has been run, built or tested. Every `path:line` below was read in this session; scribe and dotfiles paths are read-only references to sibling repositories (`~/p/scribe`, `~/p/dotfiles`). Atrium does not own the archive format; this note records what Atrium should keep on its own side and why that is smaller than the backlog item assumed.

Backlog item: "Atrium side of archive v2: persist a per-writer cursor so ingest reads only the scribe pending slice; cutover still waits on scribe stage 3".

## Problem

The item's evidence, quoted from its notes:

- "Specification agreed 2026-08-31 ... a disposable per-writer cursor for incremental Atrium ingest".
- "Stage 3 remains: transport, erasure, the pending slice handed to `atrium ingest --partial`, and cutover."
- 2026-11-24 audit: "Atrium already has `ingest --partial` ..., generation recording ..., and a pending-slice + erasure-plan contract test ... No per-writer cursor code found ... Left: add the disposable per-writer cursor driving incremental ingest from export-pending/ack-pending, then live cutover after scribe parity checks. Next: read tests/test_scribe_segment_contract.py to see whether ack-pending already acts as the cursor; if so close, else implement."

What is already done, verified now:

- `atrium ingest --partial` exists and skips the sweep (`atrium/cli_parser/add_ingest_parser.py:12-17`, `atrium/commands/run_command.py:44`, `atrium/commands/run_ingest.py:100`).
- The generation of the last full ingest is stored in the index (`atrium/commands/run_ingest.py:108`, `atrium/sql/store/create_archive_generation.sql:5-8`) and compared by the doctor (`atrium/doctor/archive_generation_freshness.py:21-40`).
- The pending slice contract test exists (`tests/test_scribe_segment_contract.py:77-96`).
- Scribe has `export-pending` and `ack-pending`, and keeps the pending set itself in its own state database (`~/p/scribe/scripts/lib/conversations/ConversationArchiveState.ts:66-68`, `:325-348`; `exportPendingConversationSlice.ts:22`; `acknowledgeConversationSlice.ts:20-38`).
- The refresh pipeline in segment mode already runs capture, `export-pending`, `ingest --partial`, `ack-pending` (`~/p/dotfiles/bin/atrium/atrium-refresh:203-237`), and a live segment root with the switch file exists on this machine (`~/p/wiki/conversations/segments/current-generation.json` names generation `ab112c43...`; `~/.local/state/rocket-agents/conversations/segment-mode` is present; the index row `archive_generation` holds the same id; checked read-only).

What is outstanding:

1. The question the audit left open is answered below: `ack-pending` plus scribe's `pending_deliveries` table already is the per-conversation delivery cursor. The "per-writer" cursor of the 2026-08-31 specification (section 6.1) was designed for a journal with writer ids and sequences, and that journal was superseded (see "Current behaviour"). There are no writers in the segment store, so the item as titled has nothing to key on.
2. What is genuinely missing on the Atrium side is a durable, index-local statement of "this index was fully built from generation G and has received slices up to manifest M", enforced at ingest time. Today the decision "partial or full" is made by a shell file outside the index, which can disagree with the index (see Current behaviour, point 6), and `--partial` into an empty or foreign index silently produces a one-conversation index (`tests/test_scribe_segment_contract.py:92-96` pins exactly that as intended behaviour).
3. Scribe's own remaining stage 3 items are tracked in scribe (`~/p/scribe/todo/open/t-298e8055-4955-4a2c-8372-024ab0f48987.json`, in progress): the 2026-11-24 audit there says freeze-sentinel refusal, the recovery drill and the live cutover were landing, and that the plan file was never updated after cutover. I could not verify which of those are fully closed (see "Could not verify").

## Current behaviour

1. Two archive shapes exist on disk, and Atrium's ingest reads neither directly. It reads one JSONL file: either the v1 archive, or a file scribe materializes from the v2 segment store. `run_ingest` opens `archive` as text and iterates conversations (`atrium/commands/run_ingest.py:63-64`); `archive_conversations` skips blank lines (`atrium/ingest/archive_conversations.py:19-20`), raises on invalid JSON (`:21-24`) and copies the manifest line into a caller-owned dict (`:25-28`). `read_archive` states that verifying the manifest hash is layer 1's job (`atrium/ingest/read_archive.py:14-17`).
2. "Segment mode" lives outside Atrium. The dotfiles refresh decides it from a switch file (`~/p/dotfiles/bin/atrium/atrium-refresh:62`), points at `$SYNTOPICA_DATA/conversations/segments` (`:63`) and runs `scribe export-pending` then either `atrium ingest --partial` of the slice or, when the generation moved, `scribe export-materialized` plus a full `atrium ingest` (`:212-231`), then `scribe ack-pending` (`:235-237`).
3. The doctor knows the segment layout read-only: `active_generation_segments` follows `current-generation.json` to `generations/g_<id>/segments` (`atrium/doctor/active_generation_segments.py:15-23`), and `doctor --segment-inventory` adds the generation check (`atrium/cli_parser/add_doctor_parser.py:20-24`, `atrium/doctor/archive_generation_freshness.py:25-40`).
4. Active generation and what Atrium stores: one row, `archive_generation(singleton, generation_id)` (`atrium/sql/store/create_archive_generation.sql:5-8`), written only by a full ingest (`atrium/commands/run_ingest.py:107-108`; "Only a full ingest speaks for a generation: a slice covers a subset") inside the same transaction as the records, because the whole run sits in one `with connection` block (`:63`, docstring `:30-34`). The row is read by `read_archive_generation` (`atrium/store/read_archive_generation.py:8-16`). The table is created by `ensure_archive_generation` (`atrium/store/ensure_archive_generation.py:8-10`) called from `open_store` (`atrium/store/open_store.py:64`).
5. There is no migration framework. State is added as an idempotent `CREATE TABLE IF NOT EXISTS` in an `ensure_*` function called from `open_store` (`atrium/store/open_store.py:57-65`). The build stamp (`atrium/store/build_versions.py:3-7`, `:8-18`) makes an index with a different `schema` or `pipeline` refuse to open: "the remedy is always: delete it and re-ingest". There is no `migrations/` directory (checked with `ls`). So "never rewrite an applied migration" translates here to: do not edit `create_archive_generation.sql`; add a new SQL file and a new `ensure_*` unit, and do not bump `schema` for an additive table.
6. Where the delivery watermark really lives today: not in the index. The refresh keeps `INGESTED_GENERATION="$STATE/segment-generation"` (`~/p/dotfiles/bin/atrium/atrium-refresh:65`), reads it to choose partial versus full (`:216-221`) and rewrites it after `ack-pending` with a plain `echo` (`:238`). Atrium's own `archive_generation` row (point 4) is a second record of the same fact. `$STATE` is `$SYNTOPICA_DATA/atrium` (`atrium-refresh:41`), which the wiki's `.gitignore` excludes (`/atrium/`, line 72), so the file is per machine, not synced by that repository. Live today the file and the index row (read from `~/.cache/atrium/index.sqlite3`, the target of the `~/p/wiki/atrium/index.sqlite3` symlink) both hold `ab112c43...` (checked read-only). They are independent and nothing reconciles them. Concrete failure: if the index is deleted and rebuilt empty (the documented remedy for a build-stamp mismatch) while the file survives, the next refresh sees equal generations, runs `--partial`, and `ack-pending` then clears those conversations from scribe's pending set, so the index stays a subset until a generation change forces a full ingest (inferred from reading `atrium-refresh:216-238` and `acknowledgeConversationSlice.ts:20-38`; not run).
7. Replay safety already exists per conversation: a conversation whose derived rows hash equals the stored revision is skipped (`atrium/commands/run_ingest.py:76-89`). So re-delivering a slice after a crash is idempotent without any cursor.
8. A truncated or malformed line aborts the run and rolls everything back: the exception propagates out of the `with connection` block (`atrium/ingest/archive_conversations.py:24`, `atrium/commands/run_ingest.py:63`). A file cut cleanly at a line boundary is not detected: the manifest `records` count (`~/p/scribe/scripts/lib/conversations/types/ConversationExportManifest.ts:5`) is never compared with what was read; the loop counts `conversations` (`atrium/commands/run_ingest.py:65`) but only prints it (`:114-117`). For a full ingest the sweep then deletes whatever is absent (`:100-105`). Mitigation on the producer side: scribe writes the export under a temporary name and renames it into place (`~/p/scribe/scripts/lib/conversations/writeConversationExportFromRecords.ts:41,57`), so a short file at a line boundary needs a bug or a copy outside that path; the risk is real but low.
9. Writer freeze: Atrium only reports it (`atrium/doctor/writer_freeze.py:10-40`). The refresh exits 0 with a `frozen` log line before doing anything when the sentinel exists (`~/p/dotfiles/bin/atrium/atrium-refresh:85-87`), and treats scribe's exit 75 as a frozen stop, not a failure (`:143-146`; scribe plan `docs/plans/2026-10-11-segment-archive-v2-stage-3.md:321-326`). Ingest itself never checks the sentinel and does not need to: a frozen writer produces no new slice.
10. Writers and sequences do not exist in the segment store. The decision document chose "F with sealed-generation erasure" and rejected "the full option C journal, tombstone, snapshot, frontier, writer-identity, peer-membership, and acknowledgement protocol" (`docs/designs/conversation-archive-decision.md:5-7`); it says Atrium "consumes full exports for rebuilds and `atrium ingest --partial` slices for increments; it does not own a second reducer" (`:14-16`). A scribe segment header carries `generationId`, `createdAt`, `entryCount` and no writer (`~/p/scribe/scripts/lib/conversations/types/ConversationSegmentHeader.ts`); a search of scribe `scripts/` and `docs/` for `writerId`, `installationId`, `hostId`, `machineId` and `local-writer` found nothing. The only host identity is per record, not per delivery: `hosts?: string[]` on `ConversationRecord` (`~/p/scribe/scripts/lib/conversations/types/ConversationRecord.ts:25`), stored by Atrium in `record_hosts` (`atrium/sql/store/create_record_hosts.sql`). That says which hosts observed a conversation; it is not a delivery stream and does not give a cursor a key. The cursor definition of the superseded specification (`docs/designs/conversation-archive-v2.md:479-489`, tables listed at `:835-847`) therefore has no data to hold: no `coveredThrough`, no per-writer sequence, no batch hash. The specification itself says it is "Superseded as the plan, kept as the reasoning" (`docs/designs/conversation-archive-v2.md:24-31`) and that Atrium's cursors are "tables in that disposable database" (`:118`) - the one sentence that still holds.
11. Stage 3's contract with Atrium (scribe plan `:67-74`, `:97-119`): the pending slice is an ordinary export; manifests of `export-pending` and `export-materialized` carry `generationId` and `generationLineage`; Atrium reads `generationId` and `pendingDeliveries` from the inventory (`:62-65`). Atrium's decision document stage 3 text: "pass only the pending materialized slice to `atrium ingest --partial`; retain full ingest for rebuilds" (`docs/designs/conversation-archive-decision.md:310-319`).
12. Scribe's acknowledgement is conversation-granular and compare-by-record: a pending id is cleared only if the slice holds exactly what the archive materializes now; otherwise it stays pending as `stale` (`~/p/scribe/scripts/lib/conversations/acknowledgeConversationSlice.ts:6-15`, `:20-38`). A lost scribe state replays segments and marks everything pending (scribe plan `:259-260`).

History of the partial work, `git log --oneline` on the ingest, store, sql, doctor and CLI parser paths plus the contract test: `e764443` recorded the generation an index was built from; `0a3265f` made a generation's full export sweep providers it no longer holds; `508d59d` made the doctor judge freshness by the segment store; `ad9c286`, `0629a65` and `1136f5b`-derived fixtures landed the erase and slice contract tests; `b145419` names a freeze sentinel as the cause of a stale refresh. `a8a5877` carries the same title, author, timestamp and an empty diff against `0a3265f` (`git diff 0a3265f a8a5877` is empty; parents differ, `25e0fbd` versus `4c5c704`). It is not on `main`; it is reachable only from the backup refs `refs/backup/pre-author-rewrite` and `refs/backup/pre-session-trailer-rewrite`, i.e. the pre-rewrite twin of the same commit, not duplicate work. No commit adds cursor state.

## Design

### Position

Do not build the specification's per-writer batch cursor. It has no key in the segment store (Current behaviour 10), and its job - "which input has Atrium not applied yet" - is already done by scribe's `pending_deliveries` and `ack-pending` (12), with idempotent replay supplied by revision comparison (7). Build the smallest Atrium-side record that closes the real gaps: the index must be able to say what it was built from and refuse input that does not extend that, and the refresh must stop owning a second copy of that fact.

### Cursor identity and contents

- Simplification found in verification: the guard in the next section only compares the slice manifest's `generationId` with the stored generation, and the stored generation already exists as `archive_generation`. Nothing in `archive_delivery` is enforced (`manifest_sha256`, `records`, `kind` are diagnostic). The minimal build is the guard alone against `archive_generation`; add `archive_delivery` only if the owner wants delivery diagnostics, and then it is optional, not required for correctness.
- Key: the index itself. One index belongs to one machine and is fed by exactly one scribe state on that machine, so there is a single delivery stream per index. A "writer" id would add nothing; two Macs have two indexes and two scribe states, each reaching the same converged segment set by transport, never by sharing a cursor.
- Table `archive_delivery`, one row (singleton), new, beside `archive_generation`. Columns:
  - `generation_id TEXT NOT NULL`: the generation of the last accepted delivery (full or partial). Equal to `archive_generation.generation_id` after a full ingest; unchanged by partials.
  - `manifest_sha256 TEXT NOT NULL`: manifest `contentSha256` of the last delivered file, as a pointer for diagnosis. It is not trusted for correctness (`atrium/ingest/read_archive.py:14-17` keeps verification in layer 1).
  - `records INTEGER NOT NULL`: number of conversations read in that delivery.
  - `kind TEXT NOT NULL CHECK (kind IN ('full','partial'))`.
  - No timestamp from Atrium's clock. The manifest `createdAt` is informational and not ordering evidence, and clock skew between Macs must not influence anything; delivery order is whatever the refresh serialises.
- Not stored: segment ids, byte offsets, record hashes, per-writer sequences. A byte offset is meaningless on a materialized export that scribe rewrites in id order, and conversation-level idempotence is already in `conversation_revisions`.

### Why it lives in SQLite, in the same transaction

The row is written inside the existing `with connection` block (`atrium/commands/run_ingest.py:63`), so it commits or rolls back with the records. That gives the required invariant for free: the cursor can never advance past records that are not durably indexed, because both are one SQLite commit. A sidecar file would reintroduce the exact two-record divergence found in Current behaviour 6. The cursor is disposable like the index: deleting the index deletes it, and a cursor-less index is treated as "needs a full ingest".

### How ingest picks the pending slice

Scribe still picks it (`export-pending`), by its own pending set. Atrium adds only a precondition on `--partial`:

1. Read the slice manifest from the same open stream as the conversation rows.
2. If the manifest carries `generationId` (a v2 export) and the stored generation is absent or different, refuse before writing anything and exit with a dedicated code (not 4: codes 1-4 are all taken - 3 is the erase-gate refusal at `atrium/cli.py:29` and `run_erase.py:114`, 4 means "WAL incomplete, run again" at `run_compact.py:54` and `run_erase.py:119`, 2 and 1 appear in `run_erase.py:49,67`; 5 is unused in `atrium/commands/` and `cli.py`, so propose 5). If the manifest carries no `generationId` (v1 slice), keep today's behaviour.
3. Otherwise ingest the rows and preserve the stored generation.
4. A full ingest writes `archive_generation` as today (`run_ingest.py:108`).

The refresh then does not need `segment-generation`: it tries the partial ingest, and on the refusal exit code falls through to `export-materialized` plus a full ingest, or asks Atrium for the stored generation. The shell file becomes redundant and can be deleted in a later dotfiles change.

### Interaction with generations, rotation, compaction, freeze

- Generation change (erasure, reseed): the manifest generation differs from the stored one, so a partial is refused and a full ingest is the only path; the sweep removes erased conversations (`run_ingest.py:100-108`). This is the normal case the contract documents (scribe plan `:275-279`).
- Segment rotation: segments are immutable and content-addressed and scribe publishes new ones into the same generation (`atrium/doctor/active_generation_segments.py:10-13`); invisible to Atrium, which sees only slices.
- Compaction: replaced by sealed-generation replacement (decision document `:19-37`); there is no in-place compaction that moves a base under a cursor.
- Writer freeze: no change; frozen means no slice is produced, so the cursor stays put and the doctor already says why (`atrium/doctor/writer_freeze.py:36-37`).

### Files and functions that change

One exported unit per file, explicit imports.

New under `atrium/sql/store/`: `create_archive_delivery.sql`, `read_archive_delivery.sql`, `write_archive_delivery.sql`, `delete_archive_delivery.sql`.

New Python units:

- `atrium/store/ensure_archive_delivery.py` - `ensure_archive_delivery(connection)`, mirrors `ensure_archive_generation.py:8-10`.
- `atrium/store/read_archive_delivery.py` - returns the row or `None`, tolerating a missing table the way `read_archive_generation.py:8-16` does.
- `atrium/store/write_archive_delivery.py` - upsert the singleton.
- `atrium/store/archive_delivery.py` - the frozen value type (one unit: a dataclass).
- `atrium/ingest/read_archive_manifest.py` - read only the first non-blank line of an archive and return the manifest dict.
- `atrium/ingest/refuse_foreign_slice.py` - raises a dedicated error when a v2 slice does not extend the stored generation.
- `atrium/ingest/foreign_slice_error.py` - the exception type (separate file, per the one-unit rule).

Changed:

- `atrium/store/open_store.py` - call `ensure_archive_delivery` next to `ensure_archive_generation` (`:64`).
- `atrium/commands/run_ingest.py` - call the guard before the loop when `not sweep`; write the delivery row inside the transaction after the loop (full: next to `:108`; partial: always). Keep the function's existing contract.
- `atrium/commands/run_command.py` - map the guard error to the new exit code 5 (`:43-47`).
- `atrium/doctor/archive_generation_freshness.py` - optionally add `delivery` to `detail`; no severity change.

Not changed: `create_archive_generation.sql` (an applied schema), `write_conversation`, the sweep modules.

### Alternatives rejected

- Per-writer batch cursor from the specification: no writers or sequences exist in segments (Current behaviour 10).
- Sidecar JSON cursor file beside the index: cannot commit atomically with records, recreates the shell-file divergence.
- Byte offset into the materialized export: scribe rewrites the file in id order each time; offsets do not survive.
- Atrium reading segments directly and running its own reducer: rejected by the decision document (`docs/designs/conversation-archive-decision.md:14-16`).
- Per-conversation cursor table in Atrium: duplicates `ack-pending` and `conversation_revisions`.
- Keep only the dotfiles `segment-generation` file: it dies independently of the index it describes.
- Bump `schema` in `build_versions.py` for the new table: forces a full re-ingest of the whole corpus (tens of thousands of conversations; `run_ingest.py:43` cites 54,026 on 2026-10-10) for an additive change (`atrium/store/build_versions.py:3-7`).

## Edge cases

- Truncated or partial last line: still aborts and rolls back the whole run (Current behaviour 8). A truncation exactly at a line boundary is not caught today. Proposed addition: compare lines read with manifest `records` before the sweep and before the delivery row; refuse on mismatch. This also protects the full-ingest sweep from deleting conversations absent from a short file. Flagged as an open question because `read_archive.py:14-17` deliberately leaves manifest verification to scribe.
- Segment rewritten or compacted under the cursor: the cursor holds no segment reference, so it cannot dangle. A new generation changes `generationId`, which forces the full path.
- Writer id reuse: not applicable in segment mode. If the superseded writer model ever returns, this design must be redone; the singleton row would need a writer key.
- Two Macs syncing the same archive: the shell file lives under the wiki's gitignored `/atrium/` (`.gitignore:72`), so git does not carry it between Macs; other sync paths were not checked. Each index has its own `archive_delivery` row and its own scribe `pending_deliveries`. After a segment receive, scribe marks received conversations pending (scribe plan `:259-260`), so each Mac gets the other's work in its next slice. Neither cursor is shared or transported.
- Clock skew: nothing in the cursor is a time. `createdAt` is not read.
- Cursor lost or corrupt: absent row means "unknown". With the guard, `--partial` into such an index is refused (for a v2 slice) and the refresh does a full ingest, which rewrites both rows. A corrupt row raises on read; deleting the index is the already-documented remedy (`atrium/store/build_versions.py:3-7`).
- Crash between index commit and `ack-pending`: the slice stays pending in scribe and is exported again, possibly with more conversations; unchanged ones are skipped by revision (`run_ingest.py:87-89`). Safe.
- Crash between `ack-pending` and the shell file write (`atrium-refresh:238`): next run takes the full path once. Safe but costs a full export. Removing the shell file removes this window.
- First run with no cursor: a v2 slice is refused, a full ingest runs and writes both rows. A v1 archive has no `generationId` and ingests as today.
- Rollback to v1: v1 manifests carry no generation; a full ingest of the v1 archive deletes `archive_generation` (`atrium/store/write_archive_generation.py:10-12`) and must delete the delivery row the same way (`delete_archive_delivery.sql`), so a later v2 slice is refused until a v2 full ingest.
- Erase while a delivery is in flight: unchanged; the erase gate takes the instance (`atrium/cli.py:25-29`).

## Migration

Order, all additive and reversible:

1. Atrium: add the table, ensure function and read/write units; write the row on every ingest but enforce nothing. Ships with no change to behaviour.
2. Run one refresh cycle on live data (owner decision, the machine is the only live holder known). The first full ingest after the change fills the row; until then the row is absent.
3. Atrium: enable the guard for v2 slices. Dotfiles: make the refresh treat exit 5 as "do the full path". Today `set -eu` (line 21) plus the `fail` trap would turn a refused partial into "refresh FAILED" every hour (`atrium-refresh:21`, `:140-150`; the failing command is inside an `if`/`else` branch body, not a condition, so `set -e` applies), so step 3 must land in both repositories together or the dotfiles change must come first.
4. Dotfiles: delete `segment-generation` handling after a week of agreement (`atrium-refresh:65`, `:123`, `:216`, `:238`). Optional.

What waits on scribe stage 3: nothing in steps 1-2. Step 3 should wait until scribe confirms its open stage 3 checks (full-size drill, Atrium test-index parity from `export-materialized`, multi-installation transport), because the guard depends on `generationId` in `export-pending` manifests, which scribe contract fixtures pin (scribe plan `:97-119`). The live cutover appears already done on this machine (switch file and live segment root present); other holders are not verified.

Cut over: nothing to do at cutover; the guard keys on the slice manifest. Cut back: delete `archive_delivery` (or run one v1 full ingest); older Atrium code ignores the extra table because `ensure_*` only adds tables and `open_store` does not enumerate them.

## Acceptance checks

All marked not run: the machine is CPU saturated and nothing may be executed today. Expected results are predictions from reading the code.

1. Not run - `uv run pytest tests/test_archive_delivery.py -q`: a full ingest of `tests/fixtures/scribe_archive_contract_v2.jsonl` stores the fixture generation and a `full` delivery row; expected pass.
2. Not run - same file: `--partial` of `scribe_pending_slice_v2.jsonl` into an empty index exits 5 and writes nothing (replaces the behaviour pinned at `tests/test_scribe_segment_contract.py:92-96`, which must be rewritten for v2 slices and kept for slices without a generation).
3. Not run - partial into an index built from another generation exits 5; same generation succeeds and writes a `partial` row.
4. Not run - atomicity: force an exception after the loop (monkeypatched `write_archive_delivery`); expected: no conversation rows, no delivery row.
5. Not run - replay: ingest the same slice twice; second run reports all conversations unchanged and the row is identical.
6. Not run - truncation at a line boundary against manifest `records` (if the open question is accepted); expected refusal and no sweep.
7. Not run - v1 rollback: full ingest of a v1 archive clears `archive_generation` and `archive_delivery`.
8. Not run - `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest tests/ -q` as the repository gate (the same commands scribe's plan lists at `:293-299`).
9. Not run - dotfiles `./scripts/check` and a dry refresh in a scratch state directory proving exit 5 leads to the full path.

## Open questions for the owner

1. Close this item as "scribe `ack-pending` is the cursor" and file the smaller guard as a new item, or keep this item and rename it?
2. Accept exit code 5 for "partial refused, run a full ingest", and the refresh handling it?
3. Check line count against manifest `records` before the sweep (stricter than `read_archive.py:14-17`)?
4. Remove the dotfiles `segment-generation` file once the index owns the fact?
5. The stray index at `~/.atrium/index.sqlite3` (236 KB; the `archive_generation` table exists but holds 0 rows; 6 rows in `conversation_revisions`, against 116,539 in the live index): it is the documented fallback path when neither `ATRIUM_STATE`, `SYNTOPICA_DATA` nor an enclosing instance resolves (`atrium/state/state_directory.py:21,35`), so a run without the instance environment created it. The live index is `~/.cache/atrium/index.sqlite3`, reached through the symlink `~/p/wiki/atrium/index.sqlite3`. Is it safe to trash?

## Implementation outline and tests affected

Added 2026-12-08, read-only: nothing built, run or tested. Every `path:line` below was read in this session. Callers were looked up with codegraph (`codegraph_explore` on `run_ingest`, `write_archive_generation`, `read_archive_generation`, `open_store`) and confirmed with grep over `atrium/`, `tests/` and `plugins/`.

### Recommended smaller build (replaces the outline in "Files and functions that change")

Two parts of the design above are awkward against the real code. Say so plainly, then take the smaller path.

1. `read_archive_manifest` would open the archive a second time. `archive_conversations` reads the manifest from the same open handle on purpose: "the archive is replaced by rename, and opening the path again could read the next one's manifest" (`atrium/ingest/archive_conversations.py:14-17`). A pre-read by path reintroduces exactly that race. The manifest line already sits before the first conversation and `archive_conversations` copies it into the caller's `manifest` dict before yielding anything (`archive_conversations.py:25-28`). So the guard can run inside `run_ingest` on the first yielded conversation, with no extra open and no new reader unit.
2. `foreign_slice_error.py` and an exception mapped in `run_command.py` are not needed. `run_ingest` already returns an `int` (`run_ingest.py:27`, `:122`) and `run_command` already passes it through and skips `record_refresh` for any nonzero value (`run_command.py:44-47`). Returning 5 from `run_ingest` is enough. One caveat: `return` inside `with connection` commits (sqlite3 context manager), so the guard must fire before the first write. The first-conversation position does that (nothing was written; `open_store` already committed its `ensure_*` work, `open_store.py:57-65`). An empty slice (manifest only) never reaches the guard and writes nothing, so it needs none.
3. The `archive_delivery` table stays out, as the verification pass already concluded. Only the guard against `archive_generation` is built.

### Existing tests that pin today's behaviour

| Test (file:line) | Asserts today | Effect of the guard |
| --- | --- | --- |
| `tests/test_scribe_segment_contract.py:77-89` `test_a_partial_slice_writes_its_conversation_and_touches_nothing_else` | Full ingest of `EXPORT`, then `--partial` of `SLICE`; claude conversation has 3 records, other rows and vectors unchanged. `EXPORT`'s manifest has no `generationId` (fixture line 1), `SLICE`'s carries `12427b86...`. | Passes vacuously on refusal. The full export already populated three matching rows and the test never checks the return code. Update: first full-ingest a copy of `EXPORT` whose manifest line gets `generationId` `12427b86...` (written into `tmp_path` by the test; fixtures are "replace, never edit", `:6-8`). |
| `tests/test_scribe_segment_contract.py:92-96` `test_a_partial_slice_into_an_empty_index_holds_only_its_conversation` | Partial of `SLICE` into an empty index writes 3 records for claude and 0 for codex. This is the behaviour the design removes. | Fails. Rewrite as the refusal test (exit 5, no rows); keep an equivalent for a slice without `generationId`. |
| `tests/test_archive_generation_and_parity.py:42-57` `test_a_full_ingest_records_its_generation_and_a_slice_does_not` | Full ingest of `MATERIALIZED` (generation `58bbd8ca...`), then `--partial` of `SLICE` (generation `12427b86...`, line 47), and the recorded generation stays `TARGET`. | Does not fail but becomes vacuous: the slice is refused, so "a slice does not record" is no longer exercised. Fix by ingesting a slice whose manifest generation equals `TARGET` (build it in `tmp_path` from `SLICE`) or by asserting the refusal explicitly. |
| `tests/test_reconciliation_sweep.py:49-56` `test_partial_opts_out_of_the_sweep` | `--partial` of a manifest-less archive keeps unseen conversations. | Unchanged and valuable: pins the v1 path (no `generationId` means no guard). |
| `tests/test_conversation_revisions.py:162`, `:173`, `:254` | `--partial` of archives from `_write_archive`, whose manifest is `{"kind": ..., "records": 0}` (`:41`). | Unchanged: no `generationId`. Pins the v1 path. |
| `tests/test_host_provenance.py:42,58,59` | Calls `run_ingest(index, archive)` directly and expects `0`. | Unchanged: full ingest, return value `0` kept. |
| `tests/test_doctor_segment_mode.py`, `tests/test_archive_freshness_segments.py` | Mention `generationId` (grep) but run no ingest. | Unchanged. |

Affected: 2 fail and need a rewrite, 1 becomes vacuous and needs a fix, 7 stay as regression pins of the unchanged paths.

Other repository: `~/p/dotfiles/scripts/test-conversation-segments` stubs `uv ... atrium ingest` and asserts the exact command lines (`:414`, `:429`, `:441`, `:466`). It never emulates exit 5, so it does not break, but it needs a new case once the refresh handles 5 (below).

### New tests to write first

All in `tests/test_archive_generation_guard.py` (new file, same style as `tests/test_archive_generation_and_parity.py`: `state` fixture with `ATRIUM_STATE`, `main([...])`, vendored fixtures).

1. `test_a_v2_slice_into_an_empty_index_is_refused` - arrange an empty index; act `main(["--index", ix, "ingest", "--partial", SLICE])`; assert return 5, zero records, no `archive_generation` row.
2. `test_a_v2_slice_into_an_index_of_another_generation_is_refused` - full ingest of `MATERIALIZED` (generation `58bb...`), partial of `SLICE` (`12427b...`); assert 5 and the record set unchanged.
3. `test_a_v2_slice_of_the_stored_generation_is_applied` - full ingest of `EXPORT` rewritten in `tmp_path` with `generationId` `12427b...`, then partial `SLICE`; assert 0, claude has 3 records, stored generation unchanged.
4. `test_a_slice_without_a_generation_is_applied_as_today` - full ingest of a manifest-less archive, partial of another; assert 0 (covers the v1 path inside this file).
5. `test_a_refused_slice_does_not_stamp_the_refresh` - after a refusal, assert `last-refresh` is not updated (reads `state / "last-refresh"`, `atrium/cli.py:19`).
6. `test_a_refused_slice_leaves_the_index_byte_identical` - compare `select_all_records` rows before and after (loader `load_test_sql`).
7. Rewrite of `tests/test_scribe_segment_contract.py:92` into the refusal case, and of `:77` with a matching full ingest (see the table).
8. Only if the owner accepts open question 3: `test_a_full_export_shorter_than_its_manifest_is_refused` - manifest says `records: 2`, file holds 1 line; assert 5 and the sweep removed nothing.

### Ordered source changes

1. `atrium/ingest/slice_extends_generation.py` - one exported function `slice_extends_generation(manifest: dict[str, Any], stored: str | None) -> bool`: true when the manifest names no generation, or names `stored`. Imported by `atrium/commands/run_ingest.py`.
2. `atrium/commands/run_ingest.py` - import `read_archive_generation` and the new function; after `conversations += 1` at `:65`, `if not sweep and conversations == 1 and not slice_extends_generation(manifest, read_archive_generation(connection))`: print one `refused:` line to stderr and `return 5` (before any write). Update the docstring (`:36-39`) to say a v2 slice needs its generation already indexed. One added branch is the smallest change.
3. `atrium/cli_parser/add_ingest_parser.py` - extend the `--partial` help text (`:12-17`) with the exit code 5.
4. Tests as above.

No change to `open_store.py`, `run_command.py`, `write_archive_generation.py`, `create_archive_generation.sql` or the doctor.

### Callers to update

No signature changes: `run_ingest(index, archive, *, sweep=True) -> int` keeps its type and gains the value 5. `read_archive_generation(connection) -> str | None` is only called, not changed. Call sites of `run_ingest`: grep finds `atrium/commands/run_command.py:44` and `tests/test_host_provenance.py:42,58,59`; codegraph reports "4 callers in `run_command.py`" (a counting artefact: it groups the test calls under the module) and lists `tests/test_host_provenance.py`. Both agree on the set; all pass the return value through or assert `0`, so none changes. Callers of `read_archive_generation`: codegraph and grep both show only `atrium/doctor/archive_generation_freshness.py:7,21` (plus the new use). `write_archive_generation`: only `run_ingest.py:23,108`.

### Outside this repository (same step)

- `~/p/dotfiles/bin/atrium/atrium-refresh:227-231` runs `uv run atrium ingest --partial "$DELIVERED"` inside an `if` branch under `set -eu` (`:21`); the `fail` trap turns any nonzero exit into "refresh FAILED" except 75 (`:140-150`). Before the guard is enabled this branch must treat exit 5 as "fall through to `export-materialized` plus full ingest" (the `else` body at `:222-230` is the path to reuse, so refactor it into a function called by both). Must land first or together.
- `~/p/dotfiles/scripts/test-conversation-segments:409-468`: add a case where the stubbed partial exits 5 and the full chain follows.
- Optional later: `atrium-refresh:65,123,216,238` (the `segment-generation` file); line `:123` also feeds the disk-gate margin, so removing the file needs another source for "generation unchanged".
- `~/p/scribe`: no change. The guard reads `generationId`, which `export-pending` manifests already carry (the vendored slice fixture, line 1, shows it). `plugins/`: grep for `ingest` found no hook.

### Risk if only half lands

- Guard lands without the refresh change: the next refresh whose index lacks a matching stored generation runs a refused partial, exits 5, and `set -eu` plus the trap logs "refresh FAILED" every hour while the index stops advancing (and `ack-pending` is not reached, so nothing is lost, only stale).
- Refresh change lands without the guard: harmless; exit 5 never occurs.
- Tests left unchanged would fail at line 92 and miss a refusal at line 77.
- Existing live index: the stored generation is present (`ab112c43...`), so the first guarded run is accepted when scribe's slice carries that generation.

Correction notes: (a) the design's `read_archive_manifest` second-open contradicts `archive_conversations.py:14-17`; (b) the three-tests count implied in "Acceptance checks" 2 is one failing plus two vacuous (`test_archive_generation_and_parity.py:42-57`), not only the one pinned at `test_scribe_segment_contract.py:92-96`.

## Verification pass (2026-12-08)

Method: every `path:line` re-read in this repository, in `~/p/scribe` and in `~/p/dotfiles/bin/atrium/atrium-refresh`; read-only `git`, `ls` and `sqlite3 -readonly` queries; nothing built, run or written.

Checked and confirmed:

- a. `--partial` into an empty or foreign index is accepted silently: `run_ingest.py:100-108` never reads the manifest generation before the loop, `tests/test_scribe_segment_contract.py:92-96` pins a one-conversation result, and `atrium-refresh:216-221` decides from the shell file only.
- b. The generation is recorded twice (`atrium-refresh:65,238`; `run_ingest.py:108`) with no reconciliation; both held `ab112c43...` on 2026-12-08.
- c. `set -eu` (line 21) and the fail trap (`:140-150`) turn any nonzero ingest exit into "refresh FAILED"; only 75 is special-cased (`:143-146`).
- d. The manifest `records` count is never compared (the manifest dict is only read for `generationId`, `run_ingest.py:101,108`); downgraded in severity because scribe writes the export by temp file plus rename.
- e. The stray index exists (236 KB) with an empty `archive_generation` table; the cause is the `~/.atrium` fallback in `state_directory.py`, and the live index path is a symlink into `~/.cache/atrium/`.
- f. `0a3265f` and `a8a5877` have an empty diff between them; `a8a5877` is the pre-rewrite twin kept only in backup refs.

Central conclusion: supported. No writer, machine, installation or provider key exists in segment headers (`ConversationSegmentHeader.ts` has `kind`, `schemaVersion`, `generationId`, `createdAt`, `entryCount`) or in the export manifest; scribe's `pending_deliveries(conversation_id)` is keyed by conversation only. The backlog item's own notes carry no decision contradicting it: its 2026-11-24 entry ends "read ... to see whether ack-pending already acts as the cursor; if so close, else implement", and "per-writer" comes from section 6.1 of the superseded specification. Caveat added: the proposed `archive_delivery` table adds nothing enforceable beyond `archive_generation`.

Corrected in this document: exit code 4 was already taken (now 5); the history line that treated `a8a5877` as an alias; the live-index path (a symlink); the stray-index description (table exists, zero rows, cause found); the `atrium-refresh` fail-trap range (140-150) and frozen range (85-87); two scribe/Atrium line ranges; the unverified "~57,000" figure; the missing producer-side atomic write; the missing mention of per-record `hosts`; the two-Mac note about the gitignored state directory.

Verified as workable: the delivery or generation write can share the ingest transaction, because everything runs inside `with connection` (`run_ingest.py:63`) and a missing table is tolerated on read; `archive_generation` is ensured by `CREATE TABLE IF NOT EXISTS` from `open_store.py:64` with no migration directory, so an additive table needs no `schema` bump. The write for a partial must sit outside the existing `if sweep:` block (`run_ingest.py:100`).

Remains unverified: whether scribe task `t-298e8055` is closed (the file was only located, not read); behaviour of any second Mac; whether other sync paths carry `$SYNTOPICA_DATA/atrium`; all acceptance checks (not run by order); whether `pending_deliveries` replay after a lost scribe state re-marks every conversation (scribe plan `:259-260` says so; code not read).

## Recheck of the outline, 2026-12-26

This is the implementation decision for the earlier alternatives. Searching `atrium/` found no existing literal return, exit or SystemExit with code 5. Use the existing generation table alone. Read from one open archive stream, advancing the iterator to its first conversation or exhaustion before checking the captured manifest. Check even a manifest-only slice so a refusal cannot stamp freshness. In `run_ingest`, the current first-conversation guard would precede row and revision writes but follow `open_store(index)`, which can create the schema. To guarantee zero file writes for a missing index, reject a generation-bearing slice with no index before opening a writer. Read the stored generation again inside the writer transaction before changing any rows. No second archive open is needed.

An isolated run of the existing tests with `main` returning 5 instead of applying partial slices left the test at line 77 passing and the test at line 92 raising FileNotFoundError when it queried the absent index. The test at line 77 must assert success explicitly. The generation parity test at line 42 likewise ignores the partial return code. Use a matching generation for successful slices and check refusal separately. The unmodified segment, parity and service tests passed together, 32 tests. No scheduler or archive was changed by this check.

# A plain `atrium doctor` detects segment mode

Status: proposal, 2026-12-08. Nothing in this document was run: the machine was CPU-saturated and the owner forbade builds, tests, linters and `atrium` commands. Every claim about behaviour comes from reading the source at the cited line. Backlog item: "Make a plain atrium doctor detect segment mode instead of checking the frozen v1 archive".

## Problem

The backlog item's evidence, verbatim:

- "Observed 2026-11-27 14:29: plain `atrium doctor` ran the v1 checks (archive-schema, index-coverage, synthesis, synthesis-events) and FAILed synthesis-events with '3 conversations absent', while the refresh's own `doctor --publish --segment-inventory` at 14:26:57 reported all 8 checks ok (status/doctor.json)."
- "Cause: run_doctor switches to segment mode only when the caller passes --segment-inventory; atrium-refresh decides that with dotfiles/bin/conversation-segment-mode and $STATE/segment-inventory.json. A person running doctor by hand gets the frozen-world comparison run_doctor's own docstring calls false drift, and the sampled FAIL comes and goes between runs (0 absent earlier the same day)."
- Done when: "atrium doctor with no flags uses the segment inventory when segment mode is on, with a test, and prints the same checks as status/doctor.json".

The consequence is a failing exit status and a "world moved on" message (`atrium/commands/run_doctor.py:55-58`) on a healthy index, produced by the command an owner or an agent runs by hand. It trains people to ignore the doctor, which is the opposite of its purpose.

## Current behaviour

### What `atrium doctor` does

- `run_doctor` (library) decides the mode from one argument: `inventory is not None` means segment mode (`atrium/doctor/run_doctor.py:37-38`, branch at `:48`). It first runs five checks that do not read the v1 file: entry points, prompt retrieval, archive freshness, refresh health, writer freeze (`:40-47`).
- Segment branch (`atrium/doctor/run_doctor.py:48-62`): `record_total_coherence`, `fts_consistency`, `archive_generation_freshness(connection, inventory)`, then return. Eight checks in all.
- v1 branch (`:63-77`): returns early without further findings if the archive file does not exist (`:63-64`), otherwise `archive_schema_coherence`, `read_archive_admissions`, `index_coverage`, `record_total_coherence`, `fts_consistency`, `synthesis_coherence`, `synthesis_event_membership`.
- The docstring says the segment mode replaces the checks that read the frozen v1 file, which "would compare the index against a frozen world and report the conversations captured since as drift" (`:49-54`).
- The CLI handler loads the inventory only from a file the caller names: `json.loads(inventory.read_text()) if inventory is not None else None` (`atrium/commands/run_doctor.py:29-35`). The flag is `--segment-inventory FILE` (`atrium/cli_parser/add_doctor_parser.py:19-24`), wired at `atrium/commands/run_command.py:109-115`.
- The archive the doctor inspects is `--archive`, default `archive_path()` (`atrium/cli_parser/add_doctor_parser.py:13`; `atrium/cli.py:20`): `<instance conversations path>/archive.jsonl`, or `~/.local/share/rocket-agents/conversations/archive.jsonl` without an instance (`atrium/state/archive_path.py:26-31`).
- There is no environment variable and no config read in `atrium/doctor/` that selects the mode.

### The checks, one by one

| Check (`Finding.check`) | Source | Reads v1 file | Segment mode today |
| --- | --- | --- | --- |
| `entrypoints` | `atrium/doctor/entry_point_health.py:69` | no | runs |
| `prompt_hook` | `atrium/doctor/prompt_retrieval_health.py` | no | runs |
| `archive` | `archive_freshness`, `atrium/doctor/archive_freshness.py:19-44` | uses `archive_written_at`, newest of v1 file and the active generation's segments directory (`atrium/doctor/archive_written_at.py:15-21`) | runs, correct in both formats |
| `refresh` | `atrium/doctor/refresh_health.py:26` | no | runs |
| `freeze` | `writer_freeze`, `atrium/doctor/writer_freeze.py:10-40` | no (sentinel only) | runs |
| `archive-schema` | `atrium/doctor/archive_schema_coherence.py:9-52` | yes, samples 2000 records and reports `broken` if the file is missing (`:19-26`) | skipped |
| `index-coverage` | `index_coverage`, fed by `read_archive_admissions` | yes | skipped |
| `record-total`, `fts` | `record_total_coherence`, `fts_consistency` | no (index only) | run |
| `synthesis` | `synthesis_coherence(registry, admissions.all_ids)` | yes (ids from the file) | skipped |
| `synthesis-events` | `atrium/doctor/synthesis_event_membership.py:11-47`, returns `ok` "not applicable" when the file is missing (`:26-33`) | yes, streams the file | skipped |
| `archive-generation` | `atrium/doctor/archive_generation_freshness.py:10-47` | no; compares `read_archive_generation(connection)` with `inventory["generationId"]` and `pendingDeliveries` | runs only with an inventory |

(Check names were read from the `check=` argument in each file. `prompt_hook` is from `prompt_retrieval_health.py:36`. The verification pass read the four bodies the first draft skipped: `index_coverage.py:22-60` works only from `admissions` (the v1 file) and the index; `synthesis_coherence.py:9-40` compares registry records with `archive_ids` from the v1 file; `refresh_health.py:21-42` reads only the stamp; `entry_point_health.py` mentions no archive. The table is right: the first two are v1-dependent, the last two are not.)

### What segment mode is, and how the rest of the system detects it

- The store: `segments/current-generation.json` names the active generation; segments live under `segments/generations/g_<id>/segments/` (`atrium/doctor/active_generation_segments.py:15-23`; design in `docs/designs/conversation-archive-decision.md:45-55`). The v1 file `archive.jsonl` sits beside the `segments/` directory (`atrium/doctor/active_generation_segments.py:15`).
- The only "is this host in segment mode" decision is a switch file, not the layout. `dotfiles/bin/conversation-segment-mode` prints `${ROCKET_AGENTS_CONVERSATION_STATE:-$HOME/.local/state/rocket-agents/conversations}/segment-mode` and exits 0 only if that file exists, 1 if not, 2 for a relative override (`~/p/dotfiles/bin/conversation-segment-mode:20-30`). Its header says it is "the one switch" that `sync-conversations` and `atrium-refresh` both ask so they cannot disagree (`:6-12`).
- `atrium-refresh` runs that script (`~/p/dotfiles/bin/atrium/atrium-refresh:61-62`), sets the store root `$SYNTOPICA_DATA/conversations/segments` (`:63`), the inventory path `$STATE/segment-inventory.json` (`:66`, with `STATE=$SYNTOPICA_DATA/atrium` at `:41`), and in segment mode writes the inventory with `scribe segments-inventory` after each run (the `segments-inventory` call in the segment branch, `:193-240`). At the end it runs `atrium doctor --publish`, adding `--segment-inventory "$SEGMENT_INVENTORY"` only in segment mode (`:331-332`).
- The Python side of Atrium has no segment-mode detector. `grep -i segment` over `atrium/` finds only the doctor files, the `--segment-inventory` plumbing, and unrelated uses of the word (episode segmentation, FTS segments). Ingest does not detect the mode: it ingests whatever file it is given, and a generation-bearing manifest triggers the wider sweep (`atrium/ingest/generation_sweep_providers.py:19-20`) and records the generation (`atrium/commands/run_ingest.py:108`). The refresh script, not Atrium, chooses between `ingest --partial` and a full ingest of a materialized export (`atrium-refresh:193-240`).
- `atrium status` does not detect it either, and reports the v1 file's age and size as "the archive": `archive.stat().st_mtime` and `.st_size` (`atrium/status/refresh_status.py:30`, `:35-38`).
- Layout detection exists in exactly one Python place: `active_generation_segments`, used by `archive_written_at`, which was added so freshness is right after the cutover (`atrium/doctor/archive_written_at.py:9-14`).
- Tests: `tests/test_doctor_segment_mode.py:47-57` (inventory supplied: `archive-generation` present, `index-coverage`, `archive-schema`, `synthesis` absent) and `:60-64` (no inventory: the v1 checks run).
- The freeze sentinel is resolved in Python by `freeze_sentinel_path()` from the same variable and default as the shell (`atrium/state/freeze_sentinel_path.py:13-23`), with one difference: a relative `ROCKET_AGENTS_CONVERSATION_STATE` makes the shell exit 2 (`conversation-segment-mode:21-27`) and the Python fall back to the default (`freeze_sentinel_path.py:20-23`).

### Live evidence on this Mac (read-only listing, 2026-12-08)

`segment-mode` exists in `~/.local/state/rocket-agents/conversations/`; `segments/current-generation.json` exists beside `archive.jsonl` in the wiki's `conversations/` directory; `segment-inventory.json` exists in the wiki's `atrium/` state directory. So today a plain `atrium doctor` here takes the v1 branch while the host is in segment mode.

## Design

Goal: one detector, in Python, that answers the same question the shell script answers, and the doctor handler uses it to supply the inventory when the caller gave none. The library function `run_doctor` keeps its signature and its meaning (`inventory is not None` means segment mode), so the existing tests and `atrium-refresh` continue to work unchanged.

### One detection function

New file `atrium/state/segment_mode_path.py` exporting `segment_mode_path(environ=None, home=None) -> Path | None`: the switch file, `freeze_sentinel_path(...).parent / "segment-mode"`, or `None` when `ROCKET_AGENTS_CONVERSATION_STATE` is set non-empty and not absolute. It reuses `freeze_sentinel_path` (`atrium/state/freeze_sentinel_path.py:8-23`) for the directory, but must test the relative case itself first: `freeze_sentinel_path` silently falls back to the default directory there (`:20-23`), where the shell exits 2 (`conversation-segment-mode:21-27`) and `atrium-refresh` treats that as v1 (`atrium-refresh:62`, inside `if`). Without the extra test a host with a relative override and a default-path switch file would run the segment branch in Python while the refresh runs v1. Every other case (unset, empty, absolute) resolves identically in both: the shell's `${VAR:-default}` and `freeze_sentinel_path`'s `declared and ...` both treat empty as unset, `$HOME` and `Path.home()` agree, and `[ -e ]` and `Path.exists()` both follow symlinks.

New file `atrium/state/segment_mode_enabled.py` exporting `segment_mode_enabled(environ=None, home=None) -> bool`: `path is not None and path.exists()`.

Why this is "reuse, not a second detector": the authority for the mode is the switch file that `conversation-segment-mode` reads (`conversation-segment-mode:6-12`). Python gains a function that reads the same file at the same path; the shell script is not duplicated in logic beyond "does this path exist". Nothing else in Atrium (ingest, status, refresh) detects the mode today, so there is no existing Python detector to share; the only shared thing is the shell switch, and the design shares that. If the owner later wants one implementation, the shell script can be reduced to `atrium segment-mode` (open question 3), not the other way round.

### What changes in the doctor

1. `atrium/commands/run_doctor.py` resolves the inventory like this: the explicit `--segment-inventory FILE` wins; else, if `segment_mode_enabled()`, `state_directory() / "segment-inventory.json"` (the file `atrium-refresh` writes, `atrium-refresh:66`, which is `$SYNTOPICA_DATA/atrium` by `:41`). The two paths coincide only while `state_directory()` resolves to the same directory: it gives `ATRIUM_STATE` first, then the instance's `atrium.path` section (`atrium/state/state_directory.py:11-35`), so a shell with `ATRIUM_STATE` set, or an instance whose `atrium.path` is not `atrium`, would read a different file. On this Mac they match (listing below); the resolver reports `archive_inventory_missing` with the path it tried, which makes a mismatch visible; else `None`. The decision is a new file `atrium/doctor/resolve_segment_inventory.py` returning `(inventory | None, Finding | None)`, so `run_doctor.py` in `commands/` stays a thin handler.
2. In segment mode with the file missing or unreadable (never produced because refresh has not completed one segment run, or it is corrupt), the doctor must not fall back to the v1 branch silently, which is exactly the false-drift bug. It runs the segment branch with an empty-handed `archive-generation` finding of severity `warn`, code `archive_inventory_missing` (or `archive_inventory_unreadable`), summary naming the path. It does not fail the run: the index may still be answering correctly, and only `broken` fails (`atrium/doctor/finding.py:7-11`).
3. In segment mode with an inventory older than the last refresh stamp, the doctor still uses it; staleness is already visible through `refresh_health` and `archive`. No new age check in the first change.
4. `atrium/doctor/run_doctor.py` gains one optional argument, `inventory_finding: Finding | None = None` (a plain `segment_mode: bool`, as first drafted, could not carry the warn finding; see correction 2 in the implementation outline). With `inventory is None` and a finding given it runs the segment branch and puts that finding in place of `archive_generation_freshness`; with an inventory it behaves as today. The existing signature stays valid because the argument defaults to `None`.
5. The CLI gains `--v1` (force the v1 checks even in segment mode, for an owner who wants the legacy comparison) and `--segment-mode` is not added: `--segment-inventory FILE` already forces the segment branch. `--v1` is optional; see open question 4.

### What doctor reports about the frozen v1 file

Informational, never a failure. In segment mode the `archive` finding (`atrium/doctor/archive_freshness.py:35-44`) keeps its meaning (newest write to either format). Optional, and not in the first change unless open question 1 is answered that way: one `ok` finding, `check="archive-v1"`, code `v1_archive_frozen` when `archive.jsonl` exists, summary "v1 archive present, last written Nd ago, not checked in segment mode", detail with `bytes` and `age_seconds`; code `v1_archive_absent` when it does not. Both are `ok`. This would put the frozen file in the published report so a reader sees it was skipped on purpose. The cost is that the check count changes from 8 to 9 in `status/doctor.json` too (the library adds it for the refresh's run as well), which departs from the backlog item's own acceptance wording ("prints the same checks as status/doctor.json", all 8 checks ok). Recommendation after the verification pass: do not add it; leave the count at 8 and put the facts in the `archive` finding's `detail`; see open question 1 for the alternative of putting the same facts into the `archive` finding's `detail`, which `doctor_report` drops anyway (`atrium/status/doctor_report.py:10-12`).

### Both, neither, or one of them

| Switch file | v1 file | Store (`current-generation.json`) | Doctor does |
| --- | --- | --- | --- |
| present | present | present | segment branch; v1 reported informational (normal today) |
| present | absent | present | segment branch; `v1_archive_absent`, ok. The v1 file may be removed after cutover |
| present | any | absent | segment branch; `archive` is `broken` `archive_missing` unless the v1 file exists (`atrium/doctor/archive_freshness.py:23-30`); `archive-generation` compares the index with an inventory that names a generation, and reports the mismatch. A switch with no store is a misconfiguration and must read as one |
| absent | present | absent | v1 branch, unchanged |
| absent | present | present | v1 branch (rollback state, or a host the store was synced to but not switched on); `archive_written_at` already takes the newer of both (`archive_written_at.py:15-21`). An informational note that a store exists is not added: it would be noise on a host that is correctly on v1 |
| absent | absent | absent | v1 branch; `archive` is `broken` `archive_missing`, then returns early (`run_doctor.py:63-64`). Unchanged |
| absent | absent | present | v1 branch; `archive` reads the store's freshness; the early return stops there. Uncertain whether any host is in this state; it reads as "switch not turned on" |

The existing silent early return in the v1 branch (`run_doctor.py:63-64`) is untouched; the `archive` finding already carries the failure.

### Files that change

New (one exported unit each): `atrium/state/segment_mode_path.py`, `atrium/state/segment_mode_enabled.py`, `atrium/doctor/resolve_segment_inventory.py`, `atrium/doctor/archive_v1_note.py` (only if the ninth check is kept), `atrium/doctor/archive_inventory_missing.py`, and a test file for each.

Edited: `atrium/commands/run_doctor.py` (call the resolver), `atrium/doctor/run_doctor.py` (optional `segment_mode` argument and the v1 note), `atrium/cli_parser/add_doctor_parser.py` (help text for `--segment-inventory`: "defaults to the host's segment inventory when segment mode is on"; optional `--v1`), `tests/test_doctor_segment_mode.py`.

Not edited: `atrium-refresh` keeps passing `--segment-inventory` explicitly (it is a repository outside this one, and an explicit flag keeps working). It can drop the argument later.

### Alternatives rejected

- Detect by layout (`active_generation_segments(archive) is not None`): true on a host that was synced the store but not switched, and on a rolled-back host, so a plain doctor would check the wrong format while the refresh checks the right one.
- Run `scribe segments-inventory` from the doctor: needs Node and `npx tsx`, takes the store's write lock path, and the doctor already costs two to three minutes (`atrium-refresh:324`).
- Make the doctor read the `segment-generation` file: it holds only the generation id the host last fully ingested, not pending deliveries.
- Auto-detect inside `run_doctor` (library): hides an environment read inside the function that tests call with explicit arguments; the tests at `tests/test_doctor_segment_mode.py:47-64` depend on explicit control.
- Add a second switch (an environment variable or a config key): the shell script explains why a file is the only switch every launcher sees (`conversation-segment-mode:8-13`).
- Fix it only in the refresh script: it already works; the bug is for the person typing `atrium doctor`.

## Edge cases

- Relative `ROCKET_AGENTS_CONVERSATION_STATE`: the shell refuses (exit 2), Python's `freeze_sentinel_path` falls back to the default path (`freeze_sentinel_path.py:20-23`). The call at `atrium-refresh:62` is inside `if`, so exit 2 reads as "not segment mode" and the refresh continues in v1 mode (no `set -e` effect). The new detector therefore must not inherit `freeze_sentinel_path`'s fallback: `segment_mode_path` returns `None` for a relative override, so both sides say v1. The doctor adds no finding for it. Needs a test.
- Inventory valid JSON but not an object (`[]`, `null`): treated as unreadable.
- Inventory with `generationId` null: `archive_generation_freshness` compares the index generation with null (`archive_generation_freshness.py:21-25`), as the existing test does (`tests/test_doctor_segment_mode.py:49`).
- Inventory written by a refresh that failed halfway: the file is written with a shell redirect (`atrium-refresh` segment branch, `>"$SEGMENT_INVENTORY"`), not atomically, so a read can see a truncated file; the doctor treats a JSON error as unreadable (warn, not fail).
- Two doctors at once (refresh's published run and a manual one): both read the same inventory; `--publish` is the refresh's alone (`add_doctor_parser.py:25-30`); a manual run never writes `status/doctor.json`.
- A host without the dotfiles (a fresh install): no switch file, v1 branch, as today.
- Environment differences between the refresh (a LaunchAgent) and a shell: the refresh's `ROCKET_AGENTS_CONVERSATION_STATE` may differ from the interactive shell's. The shell script says this is why a file is used (`conversation-segment-mode:8-13`); the Python detector reads the same variable and default, so a shell with a different override sees a different switch, exactly as `sync-conversations` would.
- `atrium status` still reports the frozen v1 file as "the archive" (`atrium/status/refresh_status.py:35-38`); see the findings list. Not part of this change.

## Migration

- Existing installs: no data migration. Behaviour changes only for a host with the switch file: a plain `atrium doctor` there now runs the same eight checks as the refresh's (plus the informational v1 line only if kept).
- Two Macs: the switch file and the inventory are per host. A host with the switch and no inventory (never completed a segment refresh) gets the `archive_inventory_missing` warning on a plain doctor, not a failure. Check both Macs after the change lands; this Mac has the switch, the inventory and the store today (listing above); the mini's state was not inspected.
- Published report: `status/doctor.json` gains one `ok` check (`archive-v1`) in segment mode, only if that check is kept. Any dashboard that asserts "8 checks" needs to tolerate a ninth; I did not find a consumer in this repository (`doctor_report` emits whatever list it is given, `atrium/status/doctor_report.py:17-26`), but external readers (the dashboard the docstring mentions at `atrium/status/refresh_status.py:23-25`) were not inspected.
- Rollback: delete the switch file (`unlink "$(conversation-segment-mode)"`, per `conversation-segment-mode:14-15`) and a plain doctor returns to the v1 branch; or revert the commit. `atrium-refresh` keeps working either way because it passes its flag explicitly.

## Acceptance checks

All "not run": nothing may be run today.

1. New unit tests for `segment_mode_enabled`: file absent returns false; file present returns true; empty environment variable uses the default path; relative override returns false. Expected: pass. Not run.
2. `resolve_segment_inventory`: explicit file wins over the switch; switch present and inventory readable returns it; switch present and file missing returns `(None, warn archive_inventory_missing)`; invalid JSON returns `archive_inventory_unreadable`; switch absent returns `(None, None)`. Expected: pass. Not run.
3. Handler test (extends `tests/test_doctor_segment_mode.py`): with a temporary state directory holding `segment-mode` and `segment-inventory.json`, the handler `atrium.commands.run_doctor.run_doctor(index, archive, stamp, as_json=True)` (the library `atrium.doctor.run_doctor.run_doctor` takes a `registry` and no `as_json`, `run_doctor.py:24-30`) with no inventory argument returns checks `archive-generation` present and `index-coverage`, `archive-schema`, `synthesis`, `synthesis-events` absent. Expected: pass. Not run.
4. Same fixture without the switch: the v1 checks run (existing test at `tests/test_doctor_segment_mode.py:60-64` must stay green unchanged). Not run.
5. Same-checks guarantee: the check names printed by a plain doctor in segment mode equal the names in `status/doctor.json` written by `atrium doctor --publish --segment-inventory <same file>`, plus `archive-v1` if kept. Not run.
6. Both-files matrix: the table above as parameterized cases in a temporary directory (switch x v1 file x store); each row's expected check codes asserted. Not run.
7. On this Mac, when idle: `atrium doctor --json | jq -r '.checks[].name'` lists the same names as `jq -r '.checks[].name' <state>/status/doctor.json`, and exit status 0 when `status/doctor.json` says `ok: true`. Not run.
8. Regression for the original symptom: a fixture whose index holds conversations absent from the v1 file, switch present: plain doctor exits 0 and prints no `synthesis-events` line. Not run.

## Open questions for the owner

1. The informational v1 line: a ninth check (`archive-v1`, always `ok`) in `status/doctor.json`, or the same facts only in the `archive` finding's `detail` (which the published report drops) so the published count stays at eight? After the verification pass this document recommends against the ninth check (it departs from the backlog item's "same checks as status/doctor.json"); the cost of adding it is a changed count for any reader that assumes eight.
2. Missing inventory in segment mode: warn (recommended: the index may still be right) or broken?
3. Should the shell script `conversation-segment-mode` later become a thin wrapper over `atrium segment-mode`, so Python is the single implementation? That is a change in the dotfiles repository and outside this change.
4. Do you want `--v1` to force the legacy comparison on a segment-mode host, for a deliberate look at the frozen file?
5. The synthesis checks (`synthesis`, `synthesis-events`) are skipped in segment mode, so nothing verifies registry membership against current conversations (`atrium/doctor/run_doctor.py:48-62`). Should a segment-mode equivalent be added (for example against the materialized export), or is the loss accepted? It predates this change.
6. Should `atrium status` report the store's last write instead of the v1 file's (`atrium/status/refresh_status.py:35-38`)? Same detector, separate change.

## Implementation outline and tests affected

Read-only pass, 2026-12-08, nothing run. Callers were found twice: `codegraph_explore` and `grep -rn` over `atrium/`, `tests/`, `hooks/`, `~/p/dotfiles`, `~/p/scribe`. Where they differ, both are stated. Test layout: `tests/` is flat, one `test_<topic>.py` per topic, helpers private (`_setup`, `_record`) inside the file, `tests/conftest.py:8-22` autouse-points `ROCKET_AGENTS_CONVERSATION_STATE` at an empty temp directory (so no test sees a real `segment-mode` file, and none needs editing for it).

Corrections to the sections above, found while reading tests and callers:

- Correction 1: "Files that change" lists one `archive_inventory_missing.py` but the design emits two codes (`archive_inventory_missing`, `archive_inventory_unreadable`). Two functions would break the one-exported-unit rule. Use one file exporting `archive_inventory_unavailable(path, code) -> Finding`.
- Correction 2: step 4 above gives the library `segment_mode: bool`, which cannot carry the warn Finding it is supposed to place in the report. Use `inventory_finding: Finding | None = None` instead (segment branch when `inventory is not None or inventory_finding is not None`). Same default-keeps-old-callers property, no bool plus side channel.
- Correction 3: "`tests/test_doctor_segment_mode.py:47-64`" is correct, but the doc never lists `tests/test_doctor_json.py:54,81` and `tests/test_doctor.py:288`, which also drive the doctor (see table).

### Existing tests that pin current behaviour

Source of the list: grep for `run_doctor`, `"doctor"`, `freeze_sentinel_path`, `segment` in `tests/` (both `atrium.doctor.run_doctor` and `atrium.commands.run_doctor`). Codegraph's blast radius named `tests/test_lane_telemetry.py` and `tests/test_archive_generation_and_parity.py` as "tested via callers"; grep shows the first has no doctor reference and the second only imports `archive_generation_freshness` (`:32`), which does not change. Neither is affected.

| Test (file:line) | Asserts today | Effect of the change |
| --- | --- | --- |
| `tests/test_doctor_segment_mode.py:47` | library `run_doctor` with an explicit inventory dict: `archive-generation` present, `index-coverage`, `archive-schema`, `synthesis` absent | Stays green unchanged. Pins that the library branch is still chosen by the argument |
| `tests/test_doctor_segment_mode.py:60` | library `run_doctor` with no inventory: `index-coverage` present, `archive-generation` absent | Stays green unchanged. This is the design's "library keeps its meaning" guard; do not edit it |
| `tests/test_doctor.py:288` | library `run_doctor` with 4 positional args, v1 archive missing: first finding `entrypoints` is `broken` | Stays green. Positional args 1-5 must keep their order, so the new keyword goes last |
| `tests/test_doctor_json.py:54` | `main([... "doctor", "--json", "--archive", absent])` with `ATRIUM_STATE` set: `archive_missing`, `refresh_never_recorded`, exit 1, no `tmp_path` in output | Stays green: conftest gives no switch file, so the resolver returns `(None, None)` and the v1 branch runs as today. It would turn red only if the resolver read the real `$HOME` switch, which is why the detector must read `ROCKET_AGENTS_CONVERSATION_STATE` and not hard-code the home path |
| `tests/test_doctor_json.py:81` | same through `--publish`: `status/doctor.json` published, exit 1 | Stays green for the same reason |
| `tests/test_writer_freeze.py:38,43` | `freeze_sentinel_path` env and relative/empty fallback | Unchanged: the plan does not edit `freeze_sentinel_path`; `segment_mode_path` adds its own relative check. The `:43` test is the proof that the fallback exists and why the new file cannot just reuse it |

Count: 0 existing tests must be edited; 6 test functions across 4 files (counting the `:38,43` pair as two) pin the behaviour that must stay green. The shell test that pins the refresh's argument stays valid too: `~/p/dotfiles/scripts/test-conversation-segments:421` (default refresh passes no `--segment-inventory`) and `:434` (segment refresh passes `doctor --publish --segment-inventory <wiki>/atrium/segment-inventory.json`). That is a reason to keep the refresh script passing the flag explicitly.

### New tests, written first (red before any source change)

Each is arrange, act, assert in words; new files follow the flat layout.

`tests/test_segment_mode_path.py`
- `test_the_switch_sits_beside_the_freeze_sentinel`: arrange env with an absolute state variable; act `segment_mode_path(env)`; assert `<state>/segment-mode`.
- `test_an_empty_variable_uses_the_home_default`: env value `""`, `home=tmp_path`; assert `<home>/.local/state/rocket-agents/conversations/segment-mode`.
- `test_a_relative_variable_means_no_switch`: env `"relative/state"`, a switch file present at the home default; assert `None` (mirrors the shell exit 2).

`tests/test_segment_mode_enabled.py`
- `test_the_switch_file_turns_the_mode_on`: create `segment-mode` under the state directory; assert true; delete it; assert false.
- `test_a_relative_variable_is_never_enabled`: relative env plus a default-path switch file; assert false.

`tests/test_resolve_segment_inventory.py`
- `test_an_explicit_file_wins_over_the_switch`: both exist with different `generationId`; act with the explicit path; assert the explicit content and no finding.
- `test_the_switch_loads_the_hosts_inventory`: switch present, `<state>/segment-inventory.json` valid; assert its dict and no finding.
- `test_a_switch_without_an_inventory_warns_with_the_path`: switch present, no file; assert `(None, warn archive_inventory_missing)` and the path in the summary.
- `test_an_unreadable_inventory_warns`: file holds `{"a"` then `[]` then `null`; assert `archive_inventory_unreadable` each time, severity `warn`.
- `test_no_switch_and_no_flag_is_the_v1_path`: assert `(None, None)`.

`tests/test_doctor_segment_mode.py` (extend; keep the two existing tests untouched, reuse `_setup`)
- `test_a_plain_handler_run_in_segment_mode_uses_the_inventory`: arrange `ATRIUM_STATE` and `ROCKET_AGENTS_CONVERSATION_STATE` temp directories, `segment-mode` and `segment-inventory.json`; act `commands.run_doctor.run_doctor(index, archive, stamp, as_json=True)` and read `capsys`; assert `archive-generation` present, `index-coverage`, `archive-schema`, `synthesis`, `synthesis-events` absent. This is the acceptance wording of the backlog item.
- `test_the_symptom_a_conversation_missing_from_the_v1_file_no_longer_fails`: index holds a conversation absent from the v1 file (the existing `_setup` already does), switch present; assert exit 0 and no `synthesis-events` line in prose output.
- `test_a_missing_inventory_warns_and_does_not_fall_back_to_v1`: switch present, no inventory; assert `archive_inventory_missing` warn, no v1 check names, exit 0.
- `test_a_finding_without_an_inventory_selects_the_segment_branch` (library): `run_doctor(..., inventory_finding=<warn>)`; assert that finding present, `archive-generation` absent, `index-coverage` absent.
- `test_the_published_check_names_match_the_explicit_flag_run`: run the handler once with `inventory=<file>` and once with the switch and no flag, same fixture; assert equal check-name lists.
- `test_an_explicit_inventory_flag_wins_even_without_the_switch`: no switch, `inventory=<file>`; assert segment checks (guards the refresh's current call).
- Optional, only if `--v1` is kept (see risk list): `test_v1_flag_forces_the_frozen_comparison_in_segment_mode`.

The both-files matrix of acceptance check 6 is a parameterized test in the same file; its four rows that the resolver decides (switch present or absent, store present or absent) are enough, since the v1-file column only changes the `archive` finding, which `archive_freshness` already covers.

### Ordered source changes

One exported unit per file. Order is red-green: each step is testable alone.

1. `atrium/state/segment_mode_path.py` exports `segment_mode_path(environ=None, home=None) -> Path | None`. Imports `freeze_sentinel_path` (`atrium/state/freeze_sentinel_path.py:8`). Relative-override test first, then `freeze_sentinel_path(environ, home).parent / "segment-mode"`. Imported by step 2 only.
2. `atrium/state/segment_mode_enabled.py` exports `segment_mode_enabled(environ=None, home=None) -> bool`. Imports step 1. Imported by step 4 only.
3. `atrium/doctor/archive_inventory_unavailable.py` exports `archive_inventory_unavailable(path, code) -> Finding` (check `archive-generation`, severity `warn`, code is `archive_inventory_missing` or `archive_inventory_unreadable`). Imports `atrium/doctor/finding.py`. Imported by step 4 only.
4. `atrium/doctor/resolve_segment_inventory.py` exports `resolve_segment_inventory(explicit, environ=None, home=None) -> tuple[dict | None, Finding | None]`. Imports steps 2 and 3, and `state_directory` (`atrium/state/state_directory.py:11`). Reads and parses JSON (a non-object is unreadable). Imported by step 6 only. `json`, `Path` are standard library.
5. `atrium/doctor/run_doctor.py` (library): add `inventory_finding: Finding | None = None` as the last keyword. Branch condition at `:48` becomes `inventory is not None or inventory_finding is not None`; inside the `try` at `:56-61`, append `archive_generation_freshness(connection, inventory)` when the inventory exists, else the given finding. Docstring `:37-38` gets one sentence. No new import (Finding is already imported at `:10`).
6. `atrium/commands/run_doctor.py` (handler): replace `json.loads(inventory.read_text()) if inventory is not None else None` at `:34` by a call to step 4 and pass both results through; handler body stays a thin sequence. `--v1` is not added here (see recommendation).
7. `atrium/cli_parser/add_doctor_parser.py:19-24`: change only the `--segment-inventory` help text. `atrium/commands/run_command.py:109-115` needs no edit because `inventory=args.segment_inventory` is already the explicit argument.

### Callers to update

- `atrium.doctor.run_doctor.run_doctor` (library): codegraph lists callers in `atrium/commands/run_doctor.py` and tests `tests/test_doctor.py`, `tests/test_doctor_segment_mode.py`; grep finds the same: `atrium/commands/run_doctor.py:29`, `tests/test_doctor.py:288`, `tests/test_doctor_segment_mode.py:52,62`. The new parameter is last and defaulted, so no caller must change; only `commands/run_doctor.py:29-35` changes by choice.
- `atrium.commands.run_doctor.run_doctor` (handler): codegraph says two callers in `run_command.py`; grep finds one call site, `atrium/commands/run_command.py:109` (plus the import at `:8`). Its signature does not change. No tests call it directly today; the new handler tests are the first.
- `freeze_sentinel_path`: not changed. Its callers (`atrium/doctor/run_doctor.py:46`, `atrium/commands/run_status.py:54`, `atrium/commands/run_recall.py:46`, `tests/test_writer_freeze.py`) are untouched.
- `archive_generation_freshness`: unchanged; one call site, `atrium/doctor/run_doctor.py:59`.

### Outside this repository

- `~/p/dotfiles/bin/atrium/atrium-refresh:331` (`set -- --segment-inventory "$SEGMENT_INVENTORY"`) and `:332`: no change required; it keeps passing the flag. Dropping it later also requires `~/p/dotfiles/scripts/test-conversation-segments:421,434` to change in the same step, which is why it is left alone.
- `~/p/dotfiles/bin/atrium/atrium-refresh:240`: plain `>` redirect writes the inventory non-atomically. Now that a person's plain doctor also reads it, a read during a refresh can see a truncated file. The new unreadable-inventory warn covers it; the root fix is an existing backlog task (temp file plus `mv`), a separate dotfiles change that does not block this one.
- `~/p/dotfiles/bin/conversation-segment-mode:20-30`: no change; the Python detector mirrors it.
- `~/p/scribe`: nothing calls `atrium doctor`; the only hits are docs (`docs/plans/2026-10-11-segment-archive-v2-stage-3.md:285-287`). No change.
- `plugins/` and `hooks/`: no `doctor` reference except `hooks/claude-code/prompt_retrieval_missing.py:19`, which imports `has_prompt_retrieval` only. No change.

### Risk if only half lands

- Steps 1-4 without 6: dead code, no behaviour change. Safe checkpoint.
- Step 6 without 5: the handler would pass a finding the library does not accept (TypeError) in the missing-inventory case only; with an inventory it works. Land 5 before 6.
- Step 5 without 6: harmless, the argument is unused.
- 6 without a `segment_mode_path` that rejects relative overrides: a host with a relative variable and a default-path switch file would run segment checks in Python while the refresh runs v1, the detector disagreement the design warns about. Step 1's relative test is part of the first commit, not a follow-up.
- A resolver that reads `~` instead of `ROCKET_AGENTS_CONVERSATION_STATE` would make `tests/test_doctor_json.py:54,81` depend on the developer's real switch file and flip them red on this Mac.
- If the inventory directory differs from `$SYNTOPICA_DATA/atrium` (`ATRIUM_STATE` set in the shell), a plain doctor reports `archive_inventory_missing` (warn) while the refresh is healthy: a visible warn, not a false FAIL.

### Awkward points and smaller alternatives

- `--v1` (step 5 of the design): it adds a handler parameter to a function already carrying `noqa: PLR0913` (`commands/run_doctor.py:9`), a parser flag, a library argument and a test, for one owner preference. Smaller: drop it; `--archive` pointed at the v1 file does not force v1, so the only way to look at the frozen file is to unset the switch. Recommend deferring `--v1` until the owner answers open question 4.
- The `Finding` plumbing (steps 3 and 5) exists only for the missing-inventory case. Smaller: when the inventory is missing, the resolver returns `{}`; `archive_generation_freshness` then warns `archive_generation_stale` ("index built from generation X; scribe holds None"). That needs no new file and no library change, at the cost of a misleading summary and no distinct code. Recommended only if the owner prefers the least code; otherwise keep the design with the corrections above, since a distinct code is what makes a path mismatch diagnosable.
- Acceptance check 3's handler test needs the handler to read `default_registry()` and `state_directory()` (`commands/run_doctor.py:33,44`); both resolve under `ATRIUM_STATE`, so the test must set that variable as `tests/test_doctor_json.py:55` does, or it would write to the real state.

## Verification pass (2026-12-08)

Method: read-only. Every `path:line` citation was opened, the whole of `atrium/doctor/run_doctor.py`, `atrium/commands/run_doctor.py` and `atrium/cli_parser/add_doctor_parser.py` read, the four check bodies the first draft skipped read, the dotfiles scripts read, and the live state directories listed. Nothing was run.

What plain `atrium doctor` does today versus with the flag (finding 8, CONFIRMED):

- Plain: `inventory` is `None` (`commands/run_doctor.py:34`), so after the five shared checks `run_doctor.py:48` is false. It returns early if the archive file is missing (`:63-64`), else runs archive-schema, index-coverage, record-total, fts, synthesis, synthesis-events (`:65-76`): 5 + 6 = 11 checks on a v1 archive that has been frozen since the cutover.
- With `--segment-inventory FILE`: the same five, then record-total, fts, archive-generation (`:55-62`): 8 checks, v1 file never opened by those. So the backlog item's premise (plain doctor checks the frozen v1 archive) HOLDS in the current code; no environment or config read in `atrium/doctor/` selects the mode.
- The first draft's "skips `synthesis` and `synthesis-events`" is right: `run_doctor.py:48-62` has no call to either, and `synthesis_coherence` needs `admissions.all_ids` from the v1 file.

Other verdicts: finding 6 CONFIRMED (no Python detector; only `run_command.py:115`, `add_doctor_parser.py:19-24`, `active_generation_segments.py:11,15`). Finding 7 CONFIRMED (`refresh_status.py:30,35-38`). Finding 9 CONFIRMED (`conversation-segment-mode:21-27` versus `freeze_sentinel_path.py:20-23`). Finding 10 CONFIRMED (`atrium-refresh:239-240` plain `>` redirect; `:238` likewise). Finding 11 PARTLY: `conversation-archive-v2.md:89-91` shows `archive-v2/` and `current.json`, the shipped layout is in `conversation-archive-decision.md:48-53`, but v2 line 24 already declares itself superseded. Findings 1-5 are in the other document's pass.

Corrections made in this document:

- Detector disagreement found: reusing `freeze_sentinel_path` as written would resolve a relative `ROCKET_AGENTS_CONVERSATION_STATE` to the default directory, while the shell exits 2 and `atrium-refresh:62` (inside `if`) reads that as v1. `segment_mode_path` now returns `None` for a relative override. The empty, unset, absolute, `$HOME` and symlink cases agree with the shell. The "uncertain" remark about `set -e` is resolved (no effect, inside `if`).
- The unread check bodies were read; the table stands.
- Inventory path: `state_directory()` honours `ATRIUM_STATE` and the instance section, while the refresh hard-codes `$SYNTOPICA_DATA/atrium`; documented as a condition and a visible failure (`archive_inventory_missing` with the path).
- The ninth `archive-v1` check conflicts with the backlog's "same checks as status/doctor.json" and "8 checks"; now optional, recommended against.
- Acceptance check 3 used a signature that does not exist; corrected to the handler's.

Unverified: the mini's state (not inspected); external readers of `status/doctor.json`; whether `ATRIUM_STATE` is set in the refresh LaunchAgent's environment; the exact contents of the live inventory file (not opened, by design).

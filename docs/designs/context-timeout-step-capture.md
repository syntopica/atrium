# Capture the retrieval steps of a context call that times out

Status: proposal, 2026-12-08. Nothing in this document was run: the machine was CPU-saturated and the owner forbade builds, tests, indexers and `atrium` commands. Every claim about behaviour comes from reading the source at the cited line. Backlog item: "Capture the retrieval steps of a context call that still times out under load".

This document is only about capturing evidence. Why the path degrades under load (the partial rerank, the fused tail) is analysed elsewhere and is not repeated here.

## Problem

The backlog item says the deadline, the partial rerank and the long-query fixes all landed, and that the call still times out under load. Its evidence:

- "Live under synthetic load 47-64: 3 of 4 calls served (4.0-6.9 s), one `service_timeout`".
- "What is left is the retrieval passes before the rerank (history 1.0-1.6 s, curated 0.8-1.3 s at load ~15). Smallest step: capture `steps` of a timed-out call under load."
- 2026-11-05 at load 66: "1 of 4 CLI calls `service_timeout` at 7.0 s".
- The 2026-11-24 audit: "`service_timeout_response` builds an empty response and records no steps; no later commit adds a capture."

Every number above was measured by hand, in a synthetic run, with a person watching. A timeout that happens at 14:00 on a normal day under real load leaves nothing: the owner cannot say which pass was slow, how much of the client's deadline was left when it started, or whether the machine was starved (wall time far above CPU time) or genuinely busy. The fix cannot be chosen without that evidence.

## Current behaviour

### How a call records its steps

- `retrieve_context` times each pass with `timed(...)`: curated at `atrium/context/retrieve_context.py:93-104`, history at `:105-117`, the lexical-only fallback of both at `:121-137`, links at `:145`. `timed` is a stopwatch that returns `(result, ms)` (`atrium/context/timed.py:12-15`; `atrium/context/elapsed_ms.py:6-8`).
- The rerank step is timed inside `rerank_populations` (`atrium/context/rerank_populations.py:31-43`), which returns a dict with `pass`, `candidates`, `candidate_limit`, `applied`, `scored` and `ms`. It scores one hit at a time until the deadline (`atrium/context/score_until_deadline.py:21-30`).
- The `steps` list is built only at `atrium/context/retrieve_context.py:147-154` (`context_steps`, `atrium/context/context_steps.py:18-44`, three entries with `pass`, `scope`, `lane`, `candidates`, `candidate_limit`, `ms`), and the rerank step is appended at `:155-156`. Until line 147 every figure is a local variable. The response is returned at `:168`.
- The response envelope starts with `"steps": []` (`atrium/context/context_response.py:33`). Everything a caller later sees as `steps` therefore exists only after the last pass has finished.
- `finalize_context` reads `steps` to set `truncated` (`atrium/context/finalize_context.py:10-12`); `stamp_serving` adds `served_by` and the request's `elapsed_ms` (`atrium/context/stamp_serving.py:18-19`).
- What a pass contains: `context_hits` runs a lexical pass, then (lane `auto`) an embedding, a dense ranking and a fusion (`atrium/context/context_hits.py:50-86`). The `ms` of a history or curated step is the sum of all of those; the sub-parts are not reported separately.

### Where the deadline is enforced

- The CLI waits 7 s for the resident service (`atrium/context/run_context_cli.py:16-18`) and sends that as `timeout_s` (`:48`). The MCP adapter waits 20 s (`atrium/adapters/atrium_context.py:31`, request at `:66-75`).
- The client side enforces it in `request_context_service` (`atrium/serve/request_context_service.py:21-39`): it raises `TimeoutError` when the reply does not arrive in time (`:33-34`), documented at `:15-17`.
- The service takes the deadline first (`atrium/serve/serve_context_request.py:33`, computed from `timeout_s` by `atrium/serve/request_deadline.py:15-18`) and wraps the reranker in `DeadlineReranker` (`atrium/serve/serve_context_request.py:34-35`; `atrium/serve/deadline_reranker.py:23-27`, deadline less `FINISH_MARGIN_S`). That is the only place the client deadline is used. The history, curated and links passes receive no client deadline (`atrium/serve/serve_context_request.py:47-58` passes none to `context_from_index`). The lexical passes do carry fixed wall-clock budgets of their own, 3000 ms narrow and 1200 ms broad (`atrium/context/lexical_hits.py:21-22`, applied at `:66`), independent of the client; an exhausted budget is reported as a warning through `exhausted` (`atrium/context/retrieve_context.py:86-90`, `:146`). The embedding, dense ranking and fusion inside `context_hits` have no bound at all.
- The service keeps working after the client has gone: it writes the reply to a dead socket and swallows the broken pipe (`atrium/serve/context_request_handler.py:29-34`). The finished response, with all its steps, is dropped there.

### What a caller sees on timeout

- CLI: `TimeoutError` becomes `service_timeout_response(...)` and `served_by = "service_timeout"` (`atrium/context/run_context_cli.py:53-55`). That response is a fresh envelope with `steps: []`, `index_status = "unavailable"` and the warning `context_service_timeout` (`atrium/serve/service_timeout_response.py:21-24`).
- A service that is listening but answers an error, or no service at all, falls into an in-process retrieval with `CrossEncoder()` (`atrium/context/run_context_cli.py:56-69`). No deadline covers that run as a whole (the grep for `deadline` in `atrium/context/` finds only the reranker plumbing: `context_reranker.py`, `score_until_deadline.py`, `rerank_populations.py`); only the fixed lexical budgets, the 3 s rerank budget and whoever kills the process bound it.
- MCP tool: the same, `atrium/adapters/atrium_context.py:76-82` for the timeout, `:89-104` for the in-process path.
- The Codex hook: `atrium-codex` runs `atrium context` in its own process group with a 10 s wait (`plugins/atrium-codex/hooks/user_prompt_context.py:20`, `:93-113`); on expiry it sends SIGTERM to the group, waits 2 s, then SIGKILL (`:106-113`), so the process dies at 10 s (SIGTERM has no handler in the CLI) and at the latest at 12 s. The harness-level timeout of that hook is 15 s (`plugins/atrium-codex/hooks/hooks.json:12`). On any failure, or an `index_status` other than `ready`/`empty`, it injects a "context unavailable" notice (`:157-172`).
- The Claude Code `atrium-context` mod uses the same 10 s (`plugins/atrium-context/hooks/retrieval-timeout.js:3`) and retries once after any thrown failure (`plugins/atrium-context/hooks/retrieval-attempts.js:5`, loop in `plugins/atrium-context/hooks/register.js:311-325`, pause `RETRY_DELAY_MS` = 1.5 s). The retry does cover a `service_timeout`: the CLI exits 1 when `index_status` is `unavailable` (`atrium/context/run_context_cli.py:74`) and `readAnswer` throws on any non-zero exit and on any `index_status` other than `ready`/`empty` (`plugins/atrium-context/hooks/read-answer.js:11`, `:13`). So a call that times out at 7 s is asked again about 1.5 s later while the service is still finishing the first one, and one slow prompt costs the service two full retrievals. Whether the mod's own 10 s `timeoutMs` makes `$.process.run` throw or return a non-zero code is the mod SDK's behaviour and was not verified.

### What is logged or persisted per query

- `append_query_event` is called after the answer exists: `atrium/context/run_context_cli.py:72`, `atrium/adapters/atrium_context.py:81`, `:87`, `:104`. It appends one JSON line to `<state>/synthesis/queries/<UTC date>.jsonl`, mode 0600, with `O_APPEND`, and swallows any error (`atrium/telemetry/append_query_event.py:22-36`).
- The line holds `ts`, `entrypoint`, the redacted `query`, `workspace`, `lane`, `index_status`, `served_by`, `evidence` (id, score, lane, via) and `warnings` (`atrium/telemetry/query_event.py:19-37`). It holds no `steps` and no `elapsed_ms`, even though both are on the response it is built from (`stamp_serving` runs before `append_query_event` in `run_context_cli.py:71-72` and `atrium_context.py:80-81`, `:86-87`, `:103-104`; `service_timeout` responses carry `steps: []`). So today not even a successful call leaves its timings behind.
- Readers: `atrium gaps` reads that directory (`atrium/gaps/run_gaps_cli.py:13`, `atrium/gaps/read_query_events.py:10-28`, which skips torn lines at `:23-26`). `is_gap` treats any `index_status` other than `ready`/`empty` as an outage and not a gap (`atrium/gaps/is_gap.py:15-16`), so a `service_timeout` line is invisible in the gaps report.
- Lane usage is a second, separate daily file under `<state>/lane-usage/` (`atrium/telemetry/append_lane_event.py:20-31`), the precedent for a per-day diagnostic file that is not part of the synced registry. The whole `atrium/` directory of the data instance is git-ignored (`~/p/wiki/.gitignore:72`).
- The service itself logs nothing per request. Its only output is a stderr line on an unexpected exception (`atrium/serve/context_request_handler.py:26-28`).

### What is lost when the caller kills the process

| Situation | What survives | What is lost |
| --- | --- | --- |
| Service call, client gives up at 7 s | One query-event line written by the CLI, with `served_by = service_timeout` and `index_status = unavailable` | Every step: the service computed them and discarded them at `context_request_handler.py:29-34`; the CLI never had them |
| In-process fallback killed by the hook at 10 s (SIGTERM; SIGKILL at 12 s) | Nothing at all: `append_query_event` is at `run_context_cli.py:72`, after the retrieval | The query event, the steps, the fact that a call happened |
| MCP client disconnects before 20 s | Nothing, if the process is killed before `atrium_context.py:104` | Same |
| Service call that completes after the client left | Nothing | The finished response and its steps |

The in-memory `steps` are the only record of where the time went, and the code builds them last.

## Design

Smallest change that survives a kill: append a small JSON line to a per-day journal as each step finishes, before the response exists, from whichever process is doing the work. The service, not the client, is the main writer, because it is the one that keeps running after the client leaves.

### Mechanism

1. A new class `ContextJournal` (own file) holds the request id, the start `perf_counter`, the client deadline (a `time.monotonic()` value or `None`), the state directory and the thread CPU clock at the last mark. Methods: `start(...)`, `step(name, ...)`, `end(outcome, ...)`. Every method catches `OSError` and returns; the journal never changes an answer (same rule as `append_query_event`, `atrium/telemetry/append_query_event.py:14`).
2. `retrieve_context` and `context_from_index` gain one optional parameter, `journal: ContextJournal | None = None`, passed straight through. After each `timed(...)` and after `rerank_populations` the code calls `journal.step(...)` with the figures it already has. No existing figure is recomputed.
3. `serve_context_request` creates the journal from the request (it already computes the deadline at `serve_context_request.py:33`) and passes it down. `ContextRequestHandler.handle` records the end: `replied`, or `reply_dropped` when the write at `:29-34` hits the broken pipe, or `error` for the two exception paths at `:24-28`. `reply_dropped` with a positive `over_deadline_ms` is the direct measure of "the service kept working after the client left".
4. The CLI and the MCP adapter create a journal for the in-process path and pass it to `context_from_index`. Both clients also add a `request_id` field to the request they send, so the service journal and the client's query event can be joined. A service older than this change ignores the field (the request is an open dict); a service without the field generates its own id.
5. `query_event` gains `request_id`, `elapsed_ms` and a compact `steps` list (`pass`, `ms`, `candidates`, `scored`). That alone gives every completed call a timing baseline to compare a timed-out call against, with no journal involved. It is the first, independent step of the change.

### Records

One JSON object per line, schema version `v: 1`. Three kinds, written in this order for a call: `start`, one `step` per finished pass, `end`. A call killed mid-pass leaves `start` and the finished steps and no `end`; the pass that was running is the next one in the fixed order (curated, history, rerank, links, as run at `retrieve_context.py:93-145`), so no "pass began" record is needed. That keeps appends to `2 + passes` (six for a normal call).

`start`:

| Field | Meaning |
| --- | --- |
| `ts` | UTC ISO timestamp |
| `rid` | request id, 12 hex characters |
| `entry` | `service`, `in_process_cli` or `in_process_mcp` |
| `pid`, `threads` | process id and `threading.active_count()`; several concurrent service requests show up here |
| `query` | the query through `redact_sensitive_text`, cut to 200 characters (same redaction the query log uses, `atrium/telemetry/query_event.py:22`) |
| `query_chars` | length of the original query, to show the long-query case without keeping the text |
| `workspace`, `lane`, `limit` | as in the query event |
| `deadline_ms` | client wait in ms, or null when there is none |
| `load1` | one-minute load average from `os.getloadavg()` |

`step`:

| Field | Meaning |
| --- | --- |
| `rid`, `pass` | `curated`, `history`, `rerank` or `links`; `fallback: true` for the lexical-only rerun at `retrieve_context.py:121-137` |
| `t_ms` | wall ms from request start to the end of this step |
| `ms` | wall ms of this step (the value `timed` already returns) |
| `cpu_ms` | CPU ms of this thread in the step (`time.thread_time()` delta); `ms` far above `cpu_ms` means the process was starved, not busy |
| `candidates`, `candidate_limit` | counts already at hand |
| `scored`, `applied` | rerank only, from the step dict at `rerank_populations.py:35-42` |
| `deadline_left_ms` | client deadline minus now at the end of the step; negative means the step finished after the client had left; null without a deadline |
| `load1` | load average again, so a load spike inside one call is visible |

`end`:

| Field | Meaning |
| --- | --- |
| `rid`, `outcome` | `replied`, `reply_dropped`, `error` or `completed` (in-process) |
| `total_ms`, `over_deadline_ms` | wall ms; ms past the client deadline, 0 when within it |
| `warnings` | the response warning codes (fixed machine words, no text) |
| `evidence` | number of evidence items |

Load indicators are `load1` (one syscall), `cpu_ms` against `ms` (one clock read per step) and `threads`. No process scan, no `ps`, no memory probe.

### Cost on the hot path

Per call: six appends of at most about 400 bytes, each `open(O_APPEND) + write + close`, the same three system calls `append_query_event` already pays once. The records are built from figures already computed, so there is no new retrieval work. The expected cost is well under a millisecond in total against a 2-7 s call; that is an estimate and the acceptance checks below require measuring it. If it proves too high the `start` and `end` records can be merged into the first and last step.

An open file descriptor held for the life of the request is an option but is rejected: it ties a descriptor to a thread that may be abandoned, for a saving of two system calls.

### Durability

`os.write` on an `O_APPEND` descriptor puts the line in the kernel before the call returns, so it survives `SIGTERM` and `SIGKILL` of the process (the hook's group kill at `user_prompt_context.py:106-113`). It does not survive a power loss or a kernel panic; no `fsync` is used, because diagnostics are not worth a disk flush per step.

### Location, size, rotation

- Directory: `<state>/context-steps/<UTC date>.jsonl`, mode 0700 directory and 0600 file, created the way `append_lane_event` does (`atrium/telemetry/append_lane_event.py:20-31`). It is deliberately not `synthesis/queries/`: `read_query_events` yields every dict in that directory (`atrium/gaps/read_query_events.py:27-28`) and `gap_report` counts each as an answer (`atrium/gaps/gap_report.py:23-24`), so journal records there would corrupt the gaps report. It is also outside the registry directory that the machine sync carries (`atrium/telemetry/append_query_event.py:17-20`): a load journal describes one machine and should not travel.
- Size: a record is capped at 1 KiB (the query is already cut). The writer reads `os.fstat(fd).st_size` on the descriptor it has just opened; past the daily cap it writes one `{"kind":"truncated"}` line and then nothing more that day (two racing writers may each write one; harmless). The first draft claimed the query logs total 151 KB and that the cap would not bind. That was wrong: `synthesis/queries/` holds 54 files and 53.9 MB on this Mac (read-only `wc -c`, 2026-12-08), 938 calls and 3.7 MB for 2026-12-08 so far, and 1469 calls on the busiest day (2026-11-28). At six records of roughly 400 bytes (an estimate, not measured) per call, a busy day is 2-3.5 MB, so a 4 MiB cap would bind. Use 16 MiB per day, and treat merging `start` and `end` into the neighbouring steps (four records per call) as the first lever if the volume is a concern.
- Rotation: one file a day, pruned to the newest 14 files (worst case 14 x 16 MiB, in practice about 40 MB). The prune is a directory listing run by whichever process creates the day's file (detected with `O_EXCL` on first create), so in-process CLI and MCP writers are covered even when no service restarts; the service's start (`atrium/serve/serve_context.py:20`) is not a reliable trigger.

### Privacy

The journal carries the redacted query, cut to 200 characters, and no evidence text, titles or paths. That is a subset of what the query log already keeps (`query_event.py:22`, the full redacted query), under the same 0600 permissions and the same machine. The journal adds the process id, thread count and load averages, none of which identify content. The `warnings` list holds only fixed codes.

### Reading it

Phase 1 is a documented query, no new command:

```
# every call that finished after the client left
# (-R plus fromjson? skips a torn line; plain jq aborts at the first one)
jq -R -c 'fromjson? | select(.kind=="end" and .over_deadline_ms>0)' "$STATE/context-steps/2026-12-08.jsonl"

# calls with no end record (killed or crashed) and their last finished step
jq -nR '[inputs | fromjson?] | group_by(.rid)[] | select(all(.[]; .kind!="end")) | {rid: .[0].rid, query: .[0].query, last: (map(select(.kind=="step")) | last | {pass, t_ms, deadline_left_ms, load1})}' "$STATE/context-steps/2026-12-08.jsonl"

# the slowest passes, with CPU against wall time
jq -nR '[inputs | fromjson? | select(.kind=="step") | {pass, ms, cpu_ms, load1}] | sort_by(-.ms) | .[:10][]' "$STATE/context-steps/2026-12-08.jsonl"
```

`$STATE` is `$SYNTOPICA_DATA/atrium` (`~/p/dotfiles/bin/atrium/atrium-refresh:41`). These queries are not run.

Phase 2, only if the queries prove useful: `atrium context-steps --days N --slow-ms M` as a sibling of `atrium gaps` (`atrium/gaps/run_gaps_cli.py:11`), printing the same three views as JSON. Not part of the first change.

### Files that change

New, one exported unit each: `atrium/telemetry/context_journal.py` (class), `atrium/telemetry/append_journal_line.py`, `atrium/telemetry/prune_context_journal.py`, `atrium/telemetry/read_load_one_minute.py`, `atrium/telemetry/new_request_id.py`, a test for each.

Edited: `atrium/context/retrieve_context.py` and `atrium/context/context_from_index.py` (the optional `journal` parameter and the `step` calls), `atrium/serve/serve_context_request.py` (create and pass the journal), `atrium/serve/context_request_handler.py` (end record), `atrium/serve/serve_context.py` (prune at start), `atrium/context/run_context_cli.py` and `atrium/adapters/atrium_context.py` (request id, in-process journal), `atrium/telemetry/query_event.py` (request id, elapsed, steps).

### Smaller option the first draft missed

Most of the problem is answered by one record per request written by the service in `ContextRequestHandler.handle` after `serve_context_request` returns, whether the reply is delivered or dropped: `rid`, `ts`, `workspace`, `lane`, the full `steps` list and the warning codes of the finished response (all already in memory), `total_ms`, `over_deadline_ms` from the request's `timeout_s`, `load1`, and the outcome (`replied` or `reply_dropped`). The backlog's own "smallest step" is "log steps in the service on timeout", and the service has the complete steps after the client gave up. That needs one append per request, no per-step records, no `ContextJournal` threaded through `retrieve_context`, and fits the existing `append_query_event` pattern. What it cannot show is a call that never finishes (a hung pass) or an in-process call killed by the hook; those need the per-step journal. Recommended order: query-event additions, then this record, then the step journal if a hung or killed call is actually observed. The client timeouts that matter in the backlog (7 s CLI against a live service) all fall in the first two stages. The file for this record can be the same `context-steps/` directory.

### Alternatives rejected

- Add `steps` to the CLI's timeout response: the CLI has none; the steps exist only in the service, after the CLI has gone.
- Hold the steps in memory and write them in a `finally` or `atexit`: lost on `SIGKILL`, which the hook sends (`user_prompt_context.py:112`).
- Write the journal into `synthesis/queries/`: pollutes `atrium gaps` (see above) and travels with the registry sync.
- A SIGTERM handler in the CLI that dumps state: does not cover `SIGKILL`, and does nothing for the service-side steps.
- Make the service reply stream partial results: a protocol change for a diagnostic need.
- Log to the service's stderr (`context-service.log`): unbounded, unstructured and no rotation.
- Sampling or logging only slow calls: the slow call is the one whose first slow step is unknown in advance, and the full-call records are what make a slow one comparable to a fast one.

## Edge cases

- Concurrent requests in the service: each handler thread appends whole lines (`O_APPEND`); lines interleave by record, never within one. `rid` separates them.
- Torn line: a single `write()` of at most 1 KiB to an `O_APPEND` descriptor completes in the kernel even if the process is then killed, so a SIGKILL does not tear a line; only a power loss or a short write can. A torn tail has no newline, so the next append is glued to it and both records are lost to the reader. That is at most one extra lost record per torn event and the same weakness the query log has; accepted. Readers skip lines that do not parse, as `read_query_events` does (`atrium/gaps/read_query_events.py:23-26`), and the jq queries above do the same through `fromjson?`.
- The mod retries a failed retrieval once (`retrieval-attempts.js:5`): the second attempt gets its own `rid`; a pair of consecutive calls with the same `query` is the retry.
- The lexical-only fallback after a semantic failure (`retrieve_context.py:118-140`) runs the passes a second time: its steps carry `fallback: true`.
- Client without `timeout_s` (older client): no deadline, `deadline_ms` and `deadline_left_ms` are null.
- Journal directory unwritable or disk full: the write error is swallowed and one stderr line is printed, as `append_query_event` does (`append_query_event.py:35-36`); retrieval proceeds.
- Clock steps: `t_ms` and `ms` come from `perf_counter`, `deadline_left_ms` from `monotonic`; only `ts` is wall clock.
- A service older than the change on the same machine as a newer CLI: the CLI's `request_id` is ignored, no service journal is written, the CLI's own query event still gains `elapsed_ms` and `steps` (empty on a timeout). Visible as a call with a query event and no journal.
- A single pass that never returns (a hung SQLite read): `start` and the previous step remain, no `end`; the doctor-style jq query lists it. A hang inside one pass is not subdivided; see the open question on sub-pass timing.
- `threads` is process-wide, not "in-flight requests"; it is a hint, not a count.

## Migration

- Existing installs: nothing to migrate. The journal directory is created on first write. The `query_event` additions are new keys on lines of a log whose readers use `event.get(...)` (`atrium/gaps/is_gap.py:15-20`, `atrium/gaps/gap_report.py:25-38`); old lines stay valid.
- Two Macs: the journal is per machine and git-ignored (`~/p/wiki/.gitignore:72`) and outside the synced registry; each Mac needs its own service restart to pick up the code (`serve_context` is a long-lived process, `atrium/serve/serve_context.py:64-65`). Until the service restarts there is no service journal on that Mac. The mini and this Mac may be on different release checkouts: the journal depends only on the release in use on each.
- Rollback: revert the commit and delete `<state>/context-steps/`. No data is read back by any production path, so deleting it is safe. The optional `request_id` request field is ignored by an older service.
- Order of landing: first the `query_event` additions (independent, tiny, immediate baseline), then the single service-side record described under "Smaller option", then the full step journal only if the evidence shows a call that hung inside a pass.

## Acceptance checks

All "not run": nothing may be run today.

1. Unit, `ContextJournal`: three `step` calls then `end` produce four valid lines with the documented fields; `deadline_left_ms` is negative when the deadline is in the past; every method returns quietly when the directory is read-only. Expected: pass. Not run.
2. Unit, size cap: a file at the daily cap (16 MiB) gets one `truncated` line and no further records. Expected: pass. Not run.
3. Unit, rotation: with 20 daily files, prune keeps the newest 14. Expected: pass. Not run.
4. Test through `serve_context_request` with a fake reranker that sleeps past a short `timeout_s`: the journal has `start`, the step lines and an `end` with `over_deadline_ms > 0`. Expected: pass. Not run.
5. Test through `ContextRequestHandler` with a closed client socket: `end.outcome == "reply_dropped"`. Expected: pass. Not run.
6. Kill test: run the CLI in-process path under a wrapper that sends `SIGKILL` after the first step; the journal has `start` and a `step` and no `end`. Expected: pass. Not run.
7. Query event: `tests/test_stamp_serving.py` style test that a `query_event` built from a stamped response includes `elapsed_ms`, `steps` and `request_id`. Expected: pass. Not run.
8. Overhead: time 200 calls to `journal.step` on APFS; expected under 100 microseconds each. If it is above 0.5 ms, merge `start` and `end` into the neighbouring steps. Not run.
9. The jq queries above against a hand-made three-call fixture return the expected lines. Not run.
10. Real-load check, when the machine is idle enough to allow it: 20 prompts under synthetic load; every `service_timeout` query event has a journal with a `rid` and a last step. Not run.

## Open questions for the owner

1. Is a per-day journal under `<state>/context-steps/` acceptable, or should the records go into `synthesis/queries/` with a `kind` field and `gap_report` taught to ignore them? This document recommends the separate directory.
2. Is a 14-day retention and a 16 MiB per-day cap right (the first draft's 4 MiB would bind on busy days, see Location, size, rotation)?
3. Do you want sub-pass timing (lexical, embedding, dense, fusion inside `context_hits`, `atrium/context/context_hits.py:50-86`) in the first change? It needs `context_hits` to take the same journal; the backlog says the retrieval passes are what is left, so a single `history` figure of 1.0-1.6 s may not be enough to choose a fix. This document defers it.
4. Should the in-process fallback get a wall-clock bound of its own (today only the hook's kill ends it, `run_context_cli.py:56-69`)? Out of scope here; the journal only makes its cost visible.
5. Is the query text in the journal acceptable at 200 redacted characters, or should the journal carry only `query_chars` and the join to the query event?
6. Should `atrium doctor` grow a check that reads the journal (for example, the share of calls past the deadline in the last day), or is the jq query enough?

## Implementation outline and tests affected

Read-only analysis, 2026-12-08; nothing was run. Caller lists come from two sources: `codegraph_explore` (blast radius) and `grep -rn --include='*.py'` over the repository; where they differ the difference is stated. Stages follow "Order of landing": stage 1 = `query_event` additions, stage 2 = one service-side record per request, stage 3 = the per-step journal. Stages 1 and 2 are the recommended first change; stage 3 is outlined so the cost is visible.

Corrections to the text above (one line each):

- Correction: step 5 of "Mechanism" says `query_event` gains `request_id` "from the response"; no response key carries one, and adding a key to the response would reach every client of the JSON contract. Pass it as an optional keyword argument to `append_query_event` and `query_event` instead (callers below).
- Pass the trusted state argument of `serve_context` into `ContextServer`. Never derive the journal directory from the request.
- Correction: "Files that change" lists `atrium/serve/serve_context.py` for the prune. That is not needed: pruning on first create of the day's file (stated under "Rotation") makes the service-start hook redundant. Drop it from the list.
- Note: the "registry directory that the machine sync carries" (`atrium/telemetry/append_query_event.py:16-20`) sits under `<state>` = `$SYNTOPICA_DATA/atrium`, and `~/p/wiki/.gitignore:72` ignores `/atrium/`. So the git remote cannot be the carrier; the sync mechanism is not identified in this document or in the files read, and the claim "outside the registry the sync carries" is unverified. It does not change the design (a separate directory is still right for the gaps reason).

### Existing tests that pin current behaviour

None of these is expected to fail with the recommended stages, because every new parameter is optional and every new response/event key is additive. They are the tests that must stay green and that a wrong implementation would break. "Update" means an assertion worth adding, not a repair.

| Test (file:line, read) | What it asserts today | What changes |
| --- | --- | --- |
| `tests/test_query_log.py:20-30` `test_one_line_per_answer_with_ids_and_scores_only` | two appends give two lines, `entrypoint` values, evidence reduced to id/score/lane/via, no `text`, mode 0600. `RESPONSE` (`:7-17`) has no `steps`, no `elapsed_ms` | stays green; the new keys must come out as `None`/`[]` for this response (query_event reads with `.get`). Add an assertion on that default in the new tests, not here |
| `tests/test_query_log.py:33-36` unwritable log | stderr contains `query log unavailable` | none; the journal writer must not reuse this message text |
| `tests/test_query_log.py:39-46` credential redaction | `line["query"]` is redacted | none; confirms the journal can reuse `redact_sensitive_text` the same way |
| `tests/test_lane_telemetry.py:67-78` `test_mcp_entrypoints_append_once` | `context_from_index` is monkeypatched to return `{}`; `atrium_context` then stamps, appends a query event and a lane event, counts 3 lane events | stays green only if `query_event` and the new code tolerate an empty response (no `response["steps"]`, no `response["elapsed_ms"]` indexing). `stamp_serving` still adds `elapsed_ms` |
| `tests/test_context_service.py:65-83` `test_service_answers_like_in_process_retrieval` | real socket server; `[step["pass"] ...] == ["history","curated","links"]` and `ms` ints | none, provided the journal does not reorder or add to `response["steps"]`. This is the guard for stage 3 |
| `tests/test_context_service.py:161-179` slow rerank stops in time | with `timeout_s` 1.5 the reply arrives in under 1.5 s, warns `rerank_unavailable_fused_order` | none; the stage 2 append runs after the reply write and must not move before it (see changes). Timing-sensitive, so the append must stay after `wfile.write` |
| `tests/test_context_service.py:182-196` no deadline keeps the rerank budget | request without `timeout_s` | none; the new record must tolerate `timeout_s` missing (`deadline_ms` null) |
| `tests/test_context_cli_project.py:9-23` | `run_context_cli` against a fake service; only `sent["project"]` and `"served_by": "service"` in stdout are asserted; the fake returns a reply with no `steps` timing | none; the extra `request_id` key in `sent` is not asserted. The stub reply has `steps: []` so `append_query_event` must accept that |
| `tests/test_mcp_context_service.py:17-31` and `:45-55` | `sent[0]["project"]` is absolute; a `TimeoutError` yields `context_service_timeout` and never calls `context_from_index` | none; `:45-55` is the guard that stage 3 must not start an in-process run on a timeout |
| `tests/test_markdown_secret_boundary.py:70-110` | `request_context_service` stubbed as `lambda *_:` (3 positional), `context_from_index` as `lambda *_args, **_kwargs:`; the responses carry `steps: []` | none; this is why `request_context_service`'s signature must not change and why `journal=` as a keyword on `context_from_index` is safe |
| `tests/test_gaps.py:20-40` and `atrium/gaps/read_query_events.py:10-28` | `is_gap`/`gap_report` over hand-made events | none; new keys on query events are ignored (readers use `.get`) |

Count: 11 rows, 8 distinct test files; 0 expected failures, 0 mandatory edits. Direct callers of `retrieve_context` in tests (about 35 call sites in `tests/test_context.py`, `test_context_lanes.py`, `test_context_safety.py`, `test_partial_rerank.py`, `test_retirements.py`, `test_forget.py`, `test_host_provenance.py`, `test_context_indexes.py`, `test_context_service.py:68`) use keywords only and never pass `journal`, so stage 3's optional keyword does not touch them. `benchmarks/memory_compare/quality_pass.py:48` patches `atrium.context.retrieve_context.rerank_populations`; unaffected as long as the name stays imported there.

No test closes a client socket mid-reply, so nothing pins the `return` at `atrium/serve/context_request_handler.py:33-34`; stage 2 changes that branch with no existing test to break and one new test to add.

### New tests, to write first

Repo layout: flat `tests/test_<topic>.py`, shared fixtures in `tests/context_corpus.py` and `conftest.py`, servers built on a short `/tmp` path as in `tests/test_context_service.py:29-50` (AF_UNIX path limit). One file per topic, not per helper, matching `test_query_log.py` (covers `append_query_event` and `query_event` together).

Stage 1, in `tests/test_query_log.py` (extend):

- `test_the_event_carries_elapsed_steps_and_request_id`: arrange a response with `elapsed_ms: 6900` and two steps (`pass`, `ms`, `candidates`, `candidate_limit`, plus an extra `scope` key); act `append_query_event(tmp_path, response, "cli.context", request_id="abc123abc123")`; assert the line has `elapsed_ms`, `request_id` and steps cut to `pass`, `ms`, `candidates`, `scored`, with no `scope`.
- `test_an_event_without_timings_still_logs`: arrange `RESPONSE` as is; act; assert `elapsed_ms` is null, `steps` is `[]`, `request_id` is null.
- `test_a_timed_out_answer_logs_empty_steps_and_its_request_id`: arrange `service_timeout_response`-shaped response stamped `service_timeout`; assert `steps == []`, `served_by == "service_timeout"`, `request_id` present (this is the join key the service record needs).

Stage 1, in `tests/test_context_cli_project.py` (extend) and `tests/test_mcp_context_service.py` (extend):

- `test_the_cli_sends_a_request_id_and_logs_it`: arrange the fake service; act `run_context_cli`; assert `sent["request_id"]` is 12 hex characters and the single query-log line under `tmp_path/synthesis/queries` carries the same id.
- `test_the_mcp_tool_sends_a_request_id_and_logs_it`: same for `adapter.atrium_context`, reading the line from `tmp_path`.

Stage 2, new `tests/test_service_request_record.py`:

- `test_a_replied_request_leaves_one_record_with_its_steps`: arrange the `served` fixture of `test_context_service.py` and a request carrying `state` and `request_id`; act through `request_context_service`; assert `<state>/context-steps/<date>.jsonl` has one line, `kind == "service"`, `outcome == "replied"`, `rid` equals the sent id, `steps` pass names `["history","curated","links"]`.
- `test_a_request_without_state_leaves_no_record_and_still_answers`: arrange a request without `state`; assert a normal reply and no `context-steps` directory anywhere under the temp dir.
- `test_a_dropped_reply_is_recorded_with_time_over_the_deadline`: arrange a raw socket client that sends a request with `timeout_s` 0.2 and closes before reading, against a server whose embedder sleeps 0.5 s; assert the record has `outcome == "reply_dropped"` and `over_deadline_ms > 0`. (Closing the peer before the write may not raise `BrokenPipeError` on every kernel; if the dropped path cannot be provoked reliably, call the record builder directly with `outcome="reply_dropped"` and test the handler branch with a `wfile` stub that raises `BrokenPipeError`.)
- `test_an_error_reply_is_recorded_as_an_error`: arrange `index_mismatch` request; assert `outcome == "error"` and `error == "index_mismatch"`, no `steps`.
- `test_the_record_never_breaks_the_reply`: arrange `state` pointing at a path whose parent is a file; assert the client still gets its reply and stderr holds one `context steps unavailable` line.

Stage 2, new `tests/test_context_steps_file.py`:

- `test_a_line_is_appended_with_owner_only_modes`: act append twice; assert two lines, file 0600, directory 0700.
- `test_a_full_day_gets_one_truncated_line_and_no_more`: arrange a file already at the cap (use a small cap argument or a sparse file via `truncate`); assert one `{"kind":"truncated"}` line and nothing after a second append.
- `test_creating_the_days_file_prunes_to_the_newest_fourteen`: arrange 20 dated files; act first append of a new day; assert 14 remain, the newest.
- `test_concurrent_appends_are_whole_lines`: 8 threads x 50 lines like `tests/test_lane_telemetry.py:20-27`; assert 400 parseable lines.
- `test_a_torn_tail_is_skipped_by_the_documented_jq_shape`: python equivalent only (parse with `json.loads` per line, skip errors); the jq queries themselves stay unrun here (acceptance check 9).

Stage 3 (only if landed), new `tests/test_context_journal.py`:

- `test_three_steps_and_an_end_make_four_lines_after_the_start`: act `start`, `step` x3, `end`; assert five lines, fields as documented, `t_ms` nondecreasing.
- `test_deadline_left_is_negative_after_the_deadline`: arrange a deadline in the past; assert `deadline_left_ms < 0`.
- `test_a_read_only_directory_is_swallowed`: assert no exception from any method.
- `test_retrieve_context_with_a_journal_returns_the_same_answer`: arrange `tests/test_context.py` corpus; act with and without `journal=`; assert equal evidence and steps. This is the guard that the journal does not change an answer.
- `test_a_journal_logs_one_step_per_pass_in_execution_order`: assert `curated`, `history`, `links` order (execution order, which differs from the `history, curated, links` order of `response["steps"]`).
- `test_the_lexical_fallback_marks_its_steps`: arrange an embedder that raises `RuntimeError` (`tests/test_context_safety.py:13` has the shape); assert two extra steps with `fallback: true`.
- `test_a_call_stopped_after_the_first_step_leaves_no_end` (kill test, acceptance 6): run the in-process path in a subprocess that raises `SystemExit` through a stub reranker after the first step; assert `start` and a `step`, no `end`. Use a subprocess, not `os.kill`, to keep the test deterministic.

### Ordered source changes

Rule applied: one exported unit per file, new helper means new file with an explicit import. Each bullet is one file.

Stage 1 (independent, lands first):

1. `atrium/telemetry/query_event.py` (edit): add keyword `request_id: str | None = None`; add `request_id`, `elapsed_ms` (`response.get("elapsed_ms")`) and `steps` (`[{pass, ms, candidates, scored} from each step via .get]`, `[]` when absent). Called only by `append_query_event.py:27`.
2. `atrium/telemetry/append_query_event.py` (edit): add keyword `request_id: str | None = None`, pass it to `query_event` at `:27`. Update the docstring (`:13-21`) that says what a line holds.
3. `atrium/telemetry/new_request_id.py` (new): exports `new_request_id() -> str` (`secrets.token_hex(6)`). Imported by `atrium/context/run_context_cli.py` and `atrium/adapters/atrium_context.py`.
4. `atrium/context/run_context_cli.py` (edit): `rid = new_request_id()` before the request dict (`:40`); add `"request_id": rid` to the request; pass `request_id=rid` at `:72`.
5. `atrium/adapters/atrium_context.py` (edit): same, at the request dict (`:66-75`) and the three `append_query_event` calls (`:81`, `:87`, `:104`).

Stage 2 (service-side record, one append per request, no change to `retrieve_context`):

6. `atrium/telemetry/read_load_one_minute.py` (new): exports `read_load_one_minute() -> float | None`; `os.getloadavg()[0]`, `None` on `OSError`/`AttributeError`. Imported by the record builder.
7. `atrium/telemetry/prune_context_steps.py` (new): exports `prune_context_steps(directory: Path, keep: int) -> None`; deletes all but the newest `keep` `*.jsonl` by name, swallowing `OSError`. Imported by the appender.
8. `atrium/telemetry/append_context_steps_line.py` (new): exports `append_context_steps_line(state: Path, record: dict) -> None`; modelled on `append_lane_event.py:10-28` (`O_APPEND|O_NOFOLLOW`, 0700 directory, 0600 file), plus the `fstat` cap (16 MiB) and `O_EXCL` first-create detection that calls `prune_context_steps(directory, 14)`. Swallows `OSError`, prints one `atrium context steps unavailable: ...` line to stderr.
9. `atrium/serve/service_request_record.py` (new): exports `service_request_record(request, reply, outcome, started, now) -> dict`. Pure builder: `v`, `kind: "service"`, `ts`, `rid` (`request.get("request_id")` or a generated id), `workspace`, `lane`, `limit`, `deadline_ms` (from `timeout_s`), `outcome`, `total_ms`, `over_deadline_ms` (`max(0, total_ms - timeout_s*1000)`, null without `timeout_s`), `steps` (reply's `steps` cut as in stage 1, or `[]`), `warnings`, `evidence` count, `load1`, and `error` when the reply has one. No query text in this stage, so the open question on query text does not arise.
10. In `ContextRequestHandler.handle`, set `request = None` before the parse attempt and measure from entry. Write the reply before recording the outcome. A failed parse or non-object request must keep its structured error and skip the journal. Only append to server-owned state after validating a matching request state and index.
11. `~/p/dotfiles/bin/atrium/README.md:15` (outside the repo, optional): add one clause after "Log: `<state>/context-service.log`" naming `<state>/context-steps/`. No code outside the repo changes.

Stage 3 (per-step journal, only if a hung or killed call is observed):

12. `atrium/telemetry/context_journal.py` (new): exports class `ContextJournal` with `start`, `step`, `end`; holds rid, `perf_counter` start, deadline, state, last `thread_time`; builds each record and calls `append_context_steps_line` and `read_load_one_minute`. Imported by `serve_context_request.py`, `run_context_cli.py`, `atrium_context.py`.
13. `atrium/context/retrieve_context.py` (edit): add `journal: "ContextJournal | None" = None` (the 11th parameter; the `# noqa: PLR0913` at `:40` already covers it). Insert `journal.step(...)` after `:104` (curated), `:117` (history), `:137` (fallback pair), `:143` (rerank, from `reranked`), `:145` (links). Each call is guarded by `if journal is not None`, which adds about six branches to a 130-line function.
14. `atrium/context/context_from_index.py` (edit): add and forward `journal` (`:30`, `:44-55`). Not called when the store cannot open (`:37-42`); then there is a `start` and no step, which the readers must treat as "unavailable", not "killed".
15. Build an optional per-step journal with the same validated server state. Pass it to retrieval and emit one final outcome.
16. `atrium/context/run_context_cli.py` and `atrium/adapters/atrium_context.py` (edit): create the in-process journal only on the `context_from_index` path (`:59-68`, `:90-100`).

### Callers to update

| Symbol and change | codegraph | grep (`--include='*.py'`) | Update |
| --- | --- | --- | --- |
| `query_event(response, entrypoint, now)` gains optional `request_id` | callers reached through `append_query_event` only | def at `query_event.py:9`; one call, `append_query_event.py:27` | `append_query_event.py:27` |
| `append_query_event(state, response, entrypoint)` gains optional `request_id` | "8 callers" in `atrium_context.py`, `run_context_cli.py`, `tests/test_query_log.py` | production: `run_context_cli.py:72`, `atrium_context.py:81`, `:87`, `:104`; tests: `test_query_log.py:21`, `:22`, `:35`, `:41`. 4 + 4 = 8, the two sources agree | the 4 production calls; the test calls keep the default |
| `retrieve_context(...)` gains optional `journal` (stage 3) | "35 callers", production only `context_from_index.py` | production: `context_from_index.py:44`; `benchmarks/memory_compare/query_backend.py:24`; the rest are tests | `context_from_index.py:44`; the benchmark and tests keep the default |
| `context_from_index(...)` gains optional `journal` (stage 3) | "10 callers" in `serve_context_request.py`, `atrium_context.py`, `run_context_cli.py`, plus tests | production: `serve_context_request.py:47`, `atrium_context.py:90`, `run_context_cli.py:59`; tests: `test_context_lanes.py:69`, `:83`, `test_context_safety.py:51`, `:64`; stubs: `test_lane_telemetry.py:77`, `test_markdown_secret_boundary.py:86`, `test_mcp_context_service.py:53` (all accept `**kwargs`) | the 3 production calls (stage 3 only for the in-process two) |
| `ContextRequestHandler.handle` (no signature change) | called by `socketserver` | `context_server.py:7,37` wires the class | none |
| request dict gains `request_id` | n/a | built at `run_context_cli.py:40-49` and `atrium_context.py:66-75`; read by `serve_context_request.py` and the handler only; `request_deadline.py:15` reads `timeout_s` only | none else; a service older than the change ignores it |

Neither `serve_context_request`, `request_context_service`, `stamp_serving`, nor `service_timeout_response` changes signature in the recommended stages. codegraph and grep agreed on every list above; codegraph's "35 callers" for `retrieve_context` counts test call sites, which grep confirms.

### Outside this repo

Nothing has to change in the same step.

- `~/p/dotfiles/bin/atrium/atrium-refresh:41` only defines `STATE="$SYNTOPICA_DATA/atrium"`; it neither lists nor prunes `<state>` subdirectories, and it has no reference to `synthesis/queries`, `lane-usage` or `context-steps` (grep). No change.
- `~/p/dotfiles/bin/atrium/README.md:15` documents the service log; optional one-clause mention (change 11).
- `~/p/scribe`: grep for `synthesis/queries`, `lane-usage`, `queries` finds no reference. No change.
- Plugins: `plugins/atrium-codex/hooks/user_prompt_context.py:93-113` and `plugins/atrium-context/hooks/register.js:313` (`$.process.run(..., { cwd, timeoutMs })`) call the CLI and read its JSON; no response key is added, so no hook changes. The mod's retry shows up as two request ids with the same query, as the edge cases already say. No plugin test pins `timeout_s`, `request_id` or the query log (grep over `plugins/`).
- Each Mac's resident service must be restarted to pick up stage 2 (`serve_context` is long-lived), as under "Migration".

### Risk if only half lands

- Stage 1 half: `request_id` sent but not logged, or logged but not sent: the join key is null on one side; harmless, but the "timed-out call has an id" test above fails.
- Stage 2 without stage 1: records exist but cannot be joined to a query event except by query text and timestamp; usable by hand, wasteful.
- Stage 2 handler edit without the `request = None` initialisation: a malformed first line raises `UnboundLocalError` in `handle`, which is outside every `except` and would drop the connection without the structured `bad_request` reply. This is the one change that can make a working path worse.
- Stage 2 append placed before the reply write: adds the append latency to every reply and moves the client-visible time against `tests/test_context_service.py:161-179`.
- Cap without prune (or prune without cap): unbounded growth by days (14 x unbounded) or by bytes (16 MiB x unbounded days).
- Stage 3 `start` without a matching `end` path in every exit (error, dropped, `context_from_index` early return `:37-42`): every such call looks like a killed one and the "no end record" query turns into noise. This is the main reason to defer stage 3.
- A new service with an old CLI: no `request_id`, the service generates its own; records exist but do not join. An old service with a new CLI: the id is ignored; no service record. Both are visible as missing, not wrong.

### Awkward points and the smaller alternative

- The per-step journal threads a new object through `retrieve_context` (about 130 lines, already one `noqa` and a duplicated fallback block at `:118-140`) and `context_from_index`, for a case (a pass that never returns) that the backlog has not shown. The recommended first change is stages 1 and 2: five edited files, five new files, no change under `atrium/context/` except `run_context_cli.py` and `query_event` neighbours, and it answers every timeout the backlog quotes (a live service whose client left). Keep stage 3 as written here and build it only on evidence of a hang or an in-process kill.
- "One test file per new unit" in "Files that change" does not match the repo, which groups by topic (`tests/test_query_log.py` for two units). Use the topic files above.
- Compare the client state with the trusted state. For the index, use `index.absolute().parent.resolve()` as in `context_from_index`. Resolving the index itself first would compare against a cache directory for a symlinked index.
- The `start` and `end` records add two appends for no information the steps lack in stage 3; if stage 3 is built, merge them as the "Cost" section already allows, from the start.

## Verification pass (2026-12-08)

Method: read-only. Every `path:line` citation was opened; backlog item read with `tadu show`; `wc`/`ls` on the live state directory. Nothing was run.

Verdicts on the claimed findings:

1. CONFIRMED. `atrium/telemetry/query_event.py:19-37` builds ts, entrypoint, query, workspace, lane, index_status, served_by, evidence, warnings only. `stamp_serving.py:18-19` sets `elapsed_ms` and the response envelope has `steps` (`context_response.py:33`).
2. CONFIRMED, with two corrections. `append_query_event` is at `run_context_cli.py:72`, after retrieval (`:59-71`). The hook sends SIGTERM at 10 s and SIGKILL only at 12 s (`user_prompt_context.py:106-113`). "No wall-clock bound in-process" was too strong: lexical passes have fixed budgets (`lexical_hits.py:21-22`); no whole-call deadline exists (grep `deadline` in `atrium/context/` hits only reranker files).
3. CONFIRMED. `context_request_handler.py:29-34` swallows `BrokenPipeError`/`ConnectionResetError`. Nuance: after the client deadline the rerank stops early (`DeadlineReranker`), but the other passes run to the end.
4. CONFIRMED. `is_gap.py:15-16` returns False for any status other than ready/empty; `read_query_events.py:27-28` yields every dict; `gap_report.py:23-24` counts each as an answer.
5. CONFIRMED, and stronger than stated: the retry covers `service_timeout`, because the CLI exits 1 for `unavailable` (`run_context_cli.py:74`) and `read-answer.js:11,13` throws. Whether the mod's own `timeoutMs` throws was not verified.
6. CONFIRMED. grep for segment-mode, segment_mode and current-generation across `atrium/` finds only `active_generation_segments.py` (layout), `run_command.py:115` and `add_doctor_parser.py` (flag plumbing).
7. CONFIRMED. `refresh_status.py:30,35-38` uses `archive.stat()` of the v1 file.
8. CONFIRMED (see the doctor design's pass).
9. CONFIRMED. `conversation-segment-mode:21-27` exits 2; `freeze_sentinel_path.py:20-23` falls back to the default.
10. CONFIRMED. `atrium-refresh:239-240` is `>"$SEGMENT_INVENTORY"`.
11. PARTLY. `conversation-archive-v2.md:89-91` shows `archive-v2/` + `current.json`; the shipped layout is `segments/current-generation.json` + `generations/g_<id>` (`conversation-archive-decision.md:48-53`). But v2 line 24 already says "Superseded as the plan, kept as the reasoning", so it is flagged, not silently wrong. This document does not rely on either.

Corrected in this document:

- Query-log volume: the first draft said 151 KB total and that the cap would not bind. Real: 54 files, 53.9 MB; 2026-12-08 has 938 calls and 3.7 MB. Cap raised to 16 MiB, rotation trigger moved from service start to day-file creation.
- Lexical budgets added to "Where the deadline is enforced"; "no bound" statements narrowed.
- "The Claude Code hook: atrium-codex" was a mislabel; it is the Codex hook.
- Retry finding extended (covers service_timeout); hook kill timing fixed (10 s TERM, 12 s KILL).
- jq examples would abort on a torn line; rewritten with `fromjson?`. Torn-line gluing behaviour documented.
- Added "Smaller option the first draft missed" (one service-side record per request) and reordered landing.

Journal design checks: concurrent appends are safe by the same `O_APPEND` single-write argument `append_query_event` uses (lines at most 1 KiB, local APFS); query text is a subset of what the query log holds; rotation is now bounded in every process.

Unverified: the 400-byte record size and the sub-millisecond append cost (estimates, no measurement allowed); the mod SDK's timeout behaviour; whether `context-service.log` (107 KB today) rotates; behaviour of any host other than this Mac.


## Recheck of the outline, 2026-12-26

`ContextRequestHandler.handle` currently assigns `request` inside the try and returns after a dropped reply. Initializing it before the try is necessary when adding a post-reply journal. The handler also needs an object check because valid JSON can be a list or null. `serve_context_request` compares resolved index targets and accepts a client-supplied state for retrieval. Neither check authorizes a write. `serve_context(index, state)` already has the trusted folder. Carry it on the server and require the request state to match before logging there. A link from the state directory into a cache volume keeps the state directory as its parent under `index.absolute().parent.resolve()`. Cover malformed JSON, absent and foreign state, a symlinked index and a client that disconnects before reply. The existing context service, segment and parity tests passed together, 32 tests. This review did not enable telemetry.

## Implemented scope, 2026-12-26

The service records a start and an end in the private daily journal. The end includes compact completed steps, outcome, total time and overrun. A start without an end is inconclusive. The journal excludes queries, evidence, paths and warning text. The CLI and MCP query events include the request ID, elapsed time and compact steps for correlation. Clients that time out can have empty steps while the service end record carries the last completed pass. Requests with absent or mismatched state never select a journal destination. The server writes at most 1 KiB per line, stops appending at a daily target of 16 MiB and retains 14 daily files. Concurrent writers near the limit can exceed it by their in-flight lines. The per-step and in-process journals above remain proposals.

# Context serving under load: why answers degrade

Date: 2026-12-08. Sections 1–9 preserve the original read-only review and its partial verification. Section 10 completes the code review on 2026-12-26 and supersedes earlier conclusions where they differ. Every rate below carries its n. A rate on n under 30 is weak evidence.

## 1. Scope and method

Question: why do context answers degrade (partial rerank, `service_timeout`) when the machine is busy?

Method. Read-only. I read source with line numbers, the three backlog items named in the request, the launchd plist and the running process table, and the existing query log, lane-usage log, service log and refresh log (counts and field names only, no query text). I ran no build, test, benchmark, index command, `atrium context`, or database sync. The only database access was one `sqlite3 -readonly` count query (note and vector row counts). Nothing was changed, committed or pushed.

Convention. `docs/` has `designs`, `evaluations`, `plans`, `studies` and `superpowers`, and no reviews or audits folder. `docs/reviews/` is new, as requested.

How to read claims. "The code does X" is something I read at the cited line. "I infer X" is reasoning that a measurement should confirm. Every `path:line` below was read in this session. Paths are relative to `~/p/atrium` unless they start with `~`.

Machine state when I looked (21:42 local, read-only `uptime`, `ps`, `sysctl`):

- 16 logical and physical CPUs, load average 286.91 / 248.82 / 175.47. That is about 18 runnable tasks per core, above every load in the backlog measurements (13 to 112).
- One resident service, pid 80626, started 2026-11-30 03:05, nice 0, RSS about 2.3 GB, run from `~/.local/share/atrium/release` (git HEAD `039d141`). Since that start, the only change under `atrium/` is `2694794`, a synthesis refactor, so the running code matches the context path read here.
- 32 `atrium-mcp` Python processes (one per agent session), about 14 MB RSS each, so they hold no models.
- The refresh ran 21:10 to 21:33 (`~/p/wiki/atrium/refresh.log`). Its embed stage did 256 records in 134.7 s, then 98 records in 470.3 s (about 4.8 s per record, 9 times slower than the first batch minutes earlier).

## 2. The path as it is

### 2.1 Callers

**Prompt hook, as actually registered on this machine.** `~/.claude/settings.json:473` enables the plugin `atrium-context@atrium` (`plugins/atrium-context/hooks/register.js`). The shell hook `hooks/claude-code/user-prompt-context.sh` is not registered: the `UserPromptSubmit` entries at `~/.claude/settings.json:233` onward name none of the atrium hooks. The Codex plugin has its own Python hook, `plugins/atrium-codex/hooks/user_prompt_context.py`.

- The plugin runs one process per prompt: `atrium context <prompt> --project <cwd> --lane dense --limit 4 --max-chars 1400 --json` (`plugins/atrium-context/hooks/retrieval-argv.js:10`). The Codex hook builds the same command (`user_prompt_context.py:144-156`, lane default at `:149`).
- Timeouts. Plugin: 10 s per run (`retrieval-timeout.js:3`), two attempts (`retrieval-attempts.js:5`), 1.5 s pause (`retry-delay.js:3`), loop at `register.js:311-326` (catch and retry at `:320-325`). Codex hook: 10 s inside the process (`user_prompt_context.py:20,93-102`; the group is killed on timeout at `:106-113`), registered with `timeout` 15 (`plugins/atrium-codex/hooks/hooks.json:12`). Shell hook: 10 s (`hooks/claude-code/user-prompt-context.sh:35`).
- Code facts. The hook always spawns a fresh `atrium` process (Python start, argparse tree, numpy import) and does no retrieval itself. Prompts under 24 characters, or starting with `/`, `!` or `#`, are skipped (`user_prompt_context.py:37-40`).
- Correction to the brief. The hook path uses lane `dense` with limit 4, so it has no lexical lane and no RRF fusion at all. `context_hits.py:60-62` returns `lexical = []` unless the lane is `auto`, and `:82-83` returns `dense[:limit]` when lexical is empty. RRF 70/30 applies only to `atrium search`. The context path uses `HISTORY_LEXICAL_WEIGHT = 0.5` (`history_lexical_weight.py:10`) and `CURATED_LEXICAL_WEIGHT = 0.3` (`curated_lexical_weight.py:11`), and only for lane `auto`.
- What "fused tail" means on the hook path. The warning text comes from `rerank_warnings.py:6-12` and does not depend on the lane. On lane `dense` nothing is fused: the "fused order" is plain dense similarity order, 16 history plus 16 note hits (`retrieve_context.py:66` passes `depth` = 16 as the limit, and `context_hits.py:82-83` returns `dense[:limit]`). A "fused tail" is therefore the unscored suffix of the interleaved dense lists (`interleaved_hits.py`), kept in dense order behind the scored head (`reorder_scored.py:15-23`). The name is inherited from lane `auto`, where RRF fusion does run.
- Exception to "no lexical pass on the hook path" (found in verification): when a scope has no vectors, `retrieve_context.py:22-30` calls `route_pass_to_words`, and that pass runs the word lane. In the logs 32 of the dense-lane calls in the 8 days carry `history_semantic_layer_empty` (about 0.7% of dense calls), so the lexical passes are reachable from the hook, rarely.

**CLI `atrium context`** (`atrium/context/run_context_cli.py`):

- The timer starts after interpreter and import start-up (`:34`). The service wait is 7.0 s (`:18,52`).
- On `TimeoutError` it builds `service_timeout_response` (`:53-55`). That response sets `index_status = "unavailable"` (`atrium/serve/service_timeout_response.py:22`), so the CLI exits 1 (`run_context_cli.py:74`).
- On `OSError`/`ValueError` or an `"error"` reply, it retrieves in-process with a fresh `CrossEncoder()` and no dense matrix (`:56-69`).

**MCP tool `atrium_context`** (`atrium/adapters/atrium_context.py`):

- It asks the same socket service with a 20 s wait and `timeout_s` 20 (`:31,66-77`).
- On timeout it returns the `service_timeout` response (`:78-82`).
- It falls back in-process only when the service is absent or errors (`:83-100`). The fallback uses `resident_embedder()` and `resident_reranker()` (process-wide singletons, one per MCP process: `resident_embedder.py:16-28`, `resident_reranker.py:10-20`). It passes no `dense_matrix`, so the dense pass scans vectors out of SQLite (`context_hits.py:73-79`).
- With the service up, an MCP process loads no model. That matches the 14 MB RSS seen above.

**Resident service** (`atrium/serve/serve_context.py`), started by launchd (`~/Library/LaunchAgents/com.cristian.atrium-context.plist`: `zsh -lc 'exec ~/.local/bin/atrium serve-context'`, KeepAlive on failure, ThrottleInterval 30, ProcessType Interactive, no Nice key):

- Start-up (`:41-53`): load or build the dense matrix, load the embedder and run one embed, load the reranker and score one pair (60 s deadline). The socket is bound only after that (`:56`), so while it warms there is no socket and clients take the in-process path (`request_context_service.py:19-20` returns None when the socket file is missing).
- Serving: `ContextServer` is `ThreadingMixIn` with one thread per request and no cap (`context_server.py:15,22`). One process holds one embedder (shared `LazyEmbedder`, `serve_context.py:43`) and one `CrossEncoder` (`:47-51`).
- The handler notices a departed client only when it writes the reply (`context_request_handler.py:29-34`).
- Request: `serve_context_request.py:33-58` takes the client deadline first (`request_deadline.py:15-18`, `timeout_s` from arrival), wraps the reranker in `DeadlineReranker` (`:34-35`), opens a read-only connection just to read the dense generation (`:39-45`), calls `holder.current(live)` (`:46`), then `context_from_index`.

### 2.2 Stage by stage inside one request

| Stage | What the code does | Cost driver | Under CPU contention |
|---|---|---|---|
| CLI process start | `atrium` console script, `cli.py` builds the full parser; `run_command.py:1-20` imports every command module at top level; numpy is imported in the context chain | Python start plus imports, per prompt | Not measured. It is outside the 7 s timer (`run_context_cli.py:34`) but inside the hook's 10 s. |
| Socket call | `request_context_service.py:19-43`, wall-clock deadline | Wait for the service | Returns TimeoutError at 7 s; that becomes exit 1 |
| Index open (x2 per request) | `serve_context_request.py:39` for the generation, `context_from_index.py:36` again. `open_store.py:41-49`: `mode=ro`, `busy_timeout=30000`, build-stamp query. Default SQLite page cache (about 2000 pages here, per `PRAGMA cache_size`) per fresh connection | Metadata reads; relies on the OS page cache for a 7.3 GB file (`~/.cache/atrium/index.sqlite3`) | Page-cache misses become disk reads under memory pressure (inferred) |
| Pre-checks | `retrieve_context.py:68` (build stamp again), `:69` (`PRAGMA index_info` x2), `:73-75` (`any_record`), `:76-84` (matrix presence, `dense_matrix_scope(...).any()`) | A handful of small queries and mask computations | Small each; mask computed again at `context_hits.py:64` and `dense_matrix_hits.py:30` |
| Query embedding | `context_hits.py:72` `embedder.embed([query])`; `embedder.py:22,121` truncates at 2048 tokens; session options `cpu_session_options.py:23-24` (arena off, no thread or spin settings) | Transformer forward pass on the whole prompt; not deadline-aware | Runs on a default-size ORT pool; the curated pass pays it (history reuses it via `lazy_embedder.py:34-37`) |
| Dense rank | `dense_matrix_hits.py:30-37`: boolean mask, `matrix.vectors[rows]` (a copy), matmul, argsort. History without a project copies about 130k x 384 floats (about 200 MB) per request | Memory bandwidth | Slower under contention; small for project-scoped history |
| Record fetch | `dense_matrix_hits.py:40-69` reads text for up to `max(2*60,16)=120` ids per pass although the caller keeps `limit*4` (16 for the hook, `retrieve_context.py:66` and `context_hits.py:82-83`) | Random-read page I/O | About 240 primary-key reads per request, most discarded (inference: low cost when cached) |
| Lexical (lane `auto`/`words` only) | `lexical_hits.py:61-87`: AND pass (3000 ms CPU budget), then OR pass over the 32 rarest terms (1200 ms CPU budget); `atrium/retrieve/ranked_hits.py` (path corrected; the line numbers `:52-58,69` were not re-read) budgets are thread CPU time, wall at 5 budgets | FTS5 rank walk | CPU-time budgets do not shrink under contention, wall cap is 15 s and 6 s |
| Rerank | `retrieve_context.py:143`, `rerank_populations.py:31-34`: budget 3.0 s (`rerank_budget_s.py:5`), wall clock (`time.monotonic`), started after retrieval; one pair per `score` call (`score_until_deadline.py:21-29`, `cross_encoder.py:31,66-69`); the client deadline less 0.5 s caps it (`deadline_reranker.py:23,27`, `finish_margin_s.py:6`) | ONNX forward at 256 tokens, batch 1 | Shrinks directly: fewer pairs scored per second of wall time |
| Post-rerank | `linked_hits` (`retrieve_context.py:145`), `read_retirements` (`:158`, SQL `retirement_chunks.sql` scans every note chunk with `LIKE '%retired:%'`), `current_first`, `select`, `annotate_*` (`:157-164`) | Per-request scans, not budgeted beyond the 0.5 s margin | Unmeasured; see H6 |
| Reply | `sanitize_context_response` deep-copies and redacts (`atrium/context/sanitize_context_response.py`); `append_query_event` writes one line | Small | Small |

### 2.3 The deadline, concretely

Let `t0` be the moment the service accepts the request (`request_deadline.py:15-18`).

- Client gives up at `t0 + 7 s` (CLI) or `t0 + 20 s` (MCP).
- Rerank starts at `t_r`, after embedding, dense or lexical retrieval, and record fetch. Its deadline is `min(t_r + 3.0, t0 + 7 - 0.5)` for the hook path.
- The deadline is checked only before each pair (`cross_encoder.py:67-68`). One pair that runs long overshoots it. The backlog item measured one pair at 2.6 s at load 44-81.
- Earlier stages have no deadline. Retrieval, embedding and the post-rerank tail do not check the client deadline or whether the peer left. The backlog audit says the same about the lexical passes (`tadu show t-dfcba206...`, 2026-11-24 note).
- If `t_r > t0 + 6.5 s`, the first `score` raises `TimeoutError` (`cross_encoder.py:67-68`), nothing is scored, and the warning is `rerank_unavailable_fused_order` (`rerank_warnings.py:9-10`). If `t_r` is only slightly under that line, one or two pairs are still scored and the answer is a partial rerank, not "unavailable". A partial answer therefore does not show that the rerank "started with budget": a rerank starved by slow earlier stages looks the same (see the ruled-out list).
- The 3.0 s budget is fixed (`rerank_budget_s.py:5`, applied as `started + budget_s` at `rerank_populations.py:33`); only the client-deadline cap derives from the request.
- If some pairs are scored, `rerank_populations.py:39` sets `applied` false and `rerank_warnings.py:11` emits `rerank_partial_fused_tail`.

### 2.4 What is scored first when the rerank is partial

- The order is one history hit, one note, alternating, best first in each population (`interleaved_hits.py:6-13`). A cut-short rerank therefore has scored the head of both populations.
- The scored hits are moved to the front of their population by logit; unscored hits keep fused order behind them (`reorder_scored.py:15-23`).
- Evidence order merges the scored head by logit, drops scored hits under `RERANK_FLOOR = -0.8` (`merge_by_score.py:20-22`, `rerank_floor.py:8`), then alternates the unscored tail (`ordered_candidates.py:23-35`).
- `score_until_deadline.py:21-29` stops at the first failure and keeps the head. Its docstring records acceptance MRR 0.090 for discarding versus 0.245 for the first 16 scored.
- My reading: the ordering makes a partial result good, not bad. The loss is reranking depth, k about scored/2 per population. It is not a mis-ordering.

### 2.5 Candidate counts

- `retrieve_context.py:66`: `depth = limit * 4`.
- Hook, limit 4: 16 history plus 16 notes, so at most 32 pairs. MCP and CLI at limit 8: 32 plus 32, so at most 64 pairs (`rerank_populations.py:37-38`, `candidate_limit = depth * 2`).
- Idle cost is about 1.8-2.0 s for 64 pairs (backlog and `batch_session_options.py:16-19`). At load 14-16 that already leaves little of the 3 s budget.

### 2.6 Models, threads, memory map

- Two separate ORT sessions in the service: embedder (`embedder.py:108-112`, EmbeddingGemma q8, 2048-token cap) and reranker (`cross_encoder.py:105-107`, gte-multilingual-reranker int8, 256 tokens). Both are loaded once and resident (`serve_context.py:43-53`). Neither is reloaded per call.
- Both use `cpu_session_options()`: arena off, and nothing else (`cpu_session_options.py:21-24`). The code sets no `intra_op_num_threads`, no `inter_op_num_threads` and no `allow_spinning`. ORT defaults therefore apply: intra-op pool of one thread per core and spinning on. The backlog notes confirm this ("`cpu_session_options` sets no `intra_op_num_threads`", item `t-dba4a732`).
- Only the refresh's batch embedder turns spinning off (`batch_session_options.py:22-23`); the backlog item says spinning was turned off for that session only. The query paths deliberately keep spinning because the reranker was 10-15% slower without it at load 13-16 (same file, `:15-19`). So the only measurement of spinning on the reranker says spinning ON is faster. Backlog item `t-dfcba206` also records that `intra_op_num_threads=2` measured slower than the default (3.39 s against 2.38 s for 16 pairs). Both were measured at load 13-23, not at 300.
- Model files are plain files after `materialized_model_file` (`embedder.py:100-105`, `materialized_model_file.py:19-29`). Whether ORT memory-maps them is not visible in this code (ORT behaviour, not verified).
- Concurrency. Request threads share the two sessions. ORT allows concurrent `run` calls on one session. I infer they share that session's intra-op pool, so latency per pair rises with concurrent requests. No application lock serialises requests; the only locks are the model-load locks (`cross_encoder.py:56,91`, `embedder.py:45,89`) and the matrix holder lock (`dense_matrix_holder.py:30,52`).
- `LazyEmbedder.last` is one shared entry (`lazy_embedder.py:22,34-37`). In the service all requests share one `LazyEmbedder`, so a concurrent request can overwrite it between the curated and history passes of another request (inference; see H4).

### 2.7 Dense matrix

- Cached on disk as `dense-matrix.npz` (324 MB, `~/p/wiki/atrium/dense-matrix.npz`) and held in memory. Loaded at start when its generation matches the index (`dense_matrix_holder.py:33-48`, `load_dense_matrix.py:10-33`), otherwise built from the index (`build_dense_matrix.py:13-44`). It is never built per request.
- The index carries a generation counter bumped by a trigger on every `INSERT` into `vectors` (`atrium/sql/store/create_dense_generation_insert_trigger.sql`, plus the delete trigger). One refresh with 354 embeds therefore bumps it 354 times.
- Per request, `holder.current(live)` compares the generation (`dense_matrix_holder.py:50-61`). If it moved, the request is served from the old matrix with `dense_matrix_stale_rebuilding` and a background rebuild thread starts if none is alive (`:63-72`). A watcher thread polls the counter every 60 s (`watch_dense_generation.py:16-28`, interval from `serve_context.py:20`).
- A finished rebuild is thrown away if the generation moved while it ran (`dense_matrix_holder.py:84-85`), and a saved file is taken back if it moves after saving (`:86-88`).
- Index size now: 130,897 vectors (reproduced in verification with one `sqlite3 -readonly` count) and 6,879 note rows (first pass only; not re-counted). Service start-up logs show 127,826 vectors at the last start.
- A rebuild does complete: `dense-matrix.npz` has mtime 21:27 local on 2026-12-08, the minute the refresh's embed ended, so rebuilds are not discarded without end.

### 2.8 Fallbacks and bad vectors

- NaN or zero vectors are refused at every stage: `embedder.py:64-68` raises, `build_dense_matrix.py:36-37` raises, `load_dense_matrix.py:31-32` returns None, `dense_matrix_hits.py:34-35` raises, and a non-finite rerank score raises `RuntimeError` (`cross_encoder.py:70-71`), which `score_until_deadline.py:25` swallows as a stop. Providers are CPU only (`embedder.py:108-112`, `cross_encoder.py:105-107`).
- A raise from the embedder or dense pass inside `retrieve_context` falls back to the word lane with `semantic_unavailable_lexical_fallback` (`retrieve_context.py:118-140`).

## 3. What the existing logs say

Sources: `~/p/wiki/atrium/synthesis/queries/*.jsonl` (written by `append_query_event`, `atrium/telemetry/append_query_event.py:13-36`), `~/p/wiki/atrium/lane-usage/*.jsonl` (written at CLI start, `run_command.py:129`), and `context-service.log`. Counts only. Times are UTC; local is UTC+1. Window: 2026-12-01, 02, 03, 07, 08.

| Finding | Numbers |
|---|---|
All rows re-derived independently in the verification pass (section 9). "Doc cutoff" is 20:42 UTC on 2026-12-08, when the first pass read the logs; the logs kept growing, so the verification also gives numbers at 20:50 UTC. The window is 2026-12-01, 02, 03, 07, 08 (12-04 to 12-06 were left out without a stated reason; they hold 366 more lines).

| Finding | Numbers (verified) |
|---|---|
| Partial rerank rate by lane and limit (doc cutoff) | `cli dense` (limit 4, up to 32 pairs): 312 of 3748 (8%). `cli auto` (limit 8, up to 64 pairs): 45 of 253 (18%). `mcp auto`: 12 of 54 (22%, n=54). Per day, dense against auto: 12-01 4% (n=862) vs 15% (n=85); 12-02 12% (n=1110) vs 18% (n=50); 12-03 0.1% (n=723) vs 0% (n=46); 12-07 7% (n=270) vs 4% (n=24); 12-08 20% (n=916) vs 47% (n=49). Direction holds on 3 of 5 days; the auto rows are small, and lane `auto` also pays the lexical passes, so the pair count is not isolated |
| Partial rate by time of day, 2026-12-08 | 00 UTC: 0 of 49. 16 UTC: 12 of 93. 18 UTC: 6 of 82. 19 UTC: 36 of 120 (30%). 20 UTC: 78 of 144 at doc cutoff (54%; the first pass printed 74 of 130, 57%), 139 of 280 (50%) at 20:50 UTC. The "0% at 00 UTC" is a single day: on 12-01, 12-02 and 12-03 the 00 UTC hour was 3 of 110, 1 of 62 and 0 of 67 |
| Partial rate by 10-minute bin, 2026-12-08 | 19:10 5/20, 19:30 12/35, 20:10 6/29, 20:20 28/35, 20:30 37/52, 20:40 68/158, 20:50 6/34 (partial/calls). The peak is 20:20-20:40, not the bin with the most calls |
| Partial rate by concurrency (neighbours within 5 s, 2026-12-02 and 12-08, doc cutoff) | alone: 173 of 1398 (12%). 1-2 others: 82 of 506 (16%). 3+ others: 40 of 116 (34%). Within the busiest window only (20:20-20:50 UTC, 12-08): 0-2 others 62 of 140 (44%), 3-9 others 71 of 105 (68%). Concurrency and time of day are tied (the same minutes carry both), so this is a correlation, not a dose-response proof |
| Partial rate by query length | No upward trend. All days, first pass: 7% under 500 chars, 10% at 500-1000, 12% at 1000-1500, 27% at 1500-2000, 8% above 3000 (n per bucket not re-derived). Inside the busiest window (20:20-20:50 UTC, 12-08): under 500 chars 28 of 38 (74%), 1400-5000 55 of 96 (57%), over 5000 50 of 109 (46%). Quiet hours 10-18 UTC on 12-08: under 500 31 of 314 (10%), over 1400 4 of 105 (4%). Short queries are partial at least as often as long ones |
| `service_timeout` | 19 in 4059 calls at doc cutoff (first pass said 19 in 4072); 22 in 4195 at 20:50 UTC (0.5%). Clustered: five within 13 s on 12-01 at 19:00:36-19:00:49 but they are only three distinct prompts (two were retried, see H2); 12-08 20:21:16, 20:22:25, 20:22:35, then 20:34, 20:36, and three more at 20:48:12-20:48:32 |
| Timeouts by length | Median timed-out query 3.7k chars at n=19 (the first pass said 5.8k; 5.0k at n=22) against a median of 406 overall. 13 of 19 are over 1400 chars (16 of 22 at 20:50 UTC), against 24% of all queries (969 of 4059). 6 of 19 are under 110 chars (so not a length effect alone). n is 19-22: weak |
| Same-query pairing of timeouts | 14 of 22 timeouts are followed 5.6-11.8 s later by a log line with an identical query text: 12 were answered by the service, 2 timed out again (12-01 19:00). This is the plugin's retry made visible; the first pass said it could not tell retries from independent prompts |
| `in_process` fallbacks | 0 on every day in the window; last seen in the files on 2026-10-27 (8 lines that day; also 6 on 10-18 and 1 on 10-21). Only completed calls log, see below |
| `semantic_unavailable_lexical_fallback` | 0 |
| `rerank_unavailable_fused_order` | 2 in the 8 days (12-02 05:46 and 12-03 09:37 UTC); the first pass said 3; none on 12-08 |
| `lexical_budget_exhausted` | 2 (12-08), both lane `auto` |
| `dense_matrix_stale_rebuilding` | 50 in the window (54 over 8 days), at 1-3 per hour. On 12-08: 19:10 UTC (3), 20:16-20:19 UTC (3) and none after, although the refresh embed ran to 20:27 UTC and the refresh to 20:33. Partial rate among stale-flagged answers: 4 of 54 (7%), against 437 of 4564 (9.6%) among the rest |
| Starts versus completed answers (CLI) | 12-08 to doc cutoff: 979 started, 831 logged (148 missing; the first pass said 147 of 1015, so the missing count reproduces and the starts total does not). 12-08 by hour (started/logged, to 20:42 UTC): 00 UTC 83/49, 03 28/19, 07 23/13, 11 67/54, 15 85/74, 16-18 UTC 224/224 (nothing missing), 19 UTC 136/120, 20 UTC 196/142 (28% missing; the first pass said 23% at 232/179). The starts-without-record share is also 13-43% in quiet hours, so it is not a load signature. 12-01, 12-02, 12-03 starts/logged not re-derived |
| Service log | 739 `request failed: Exception('Truncation error: Sequence to truncate too short...')` lines, 52 start lines, last write 2026-11-30 03:05 (no failure since the current process started). Lines carry no timestamp |

Two properties of the logging limit these numbers:

- The query log keeps no timings and no steps. `query_event` records ts, entrypoint, query, workspace, lane, index_status, served_by, evidence ids and scores, and warnings (`atrium/telemetry/query_event.py:19-37`). `elapsed_ms` and `steps` exist on the response (`stamp_serving.py:18-19`, `context_steps.py`) but are dropped.
- Calls that never finish leave no record. A CLI killed by the hook's 10 s timeout never reaches `append_query_event` (`run_context_cli.py:72`). So the query log under-counts the failures the user sees. The starts-versus-logged gap above is an upper bound on that, because some missing starts are also exit-2 refusals (`NOT_A_PROJECT`) that the plugin retries unscoped (`register.js:314-317`). A second source of missing records: every in-process fallback that the hook kills at 10 s logs nothing, so the "0 `in_process`" row counts completed calls only.

## 4. Ranked hypotheses

Ranking after verification (section 9): H1 is first because it is the only hypothesis that the discriminating observations leave standing for the dominant symptom (partial rerank, about 10% of calls), by elimination and not by a direct measurement. H4 and H2 explain parts of the rarer `service_timeout` symptom (22 calls, 0.5%). H3 is demoted. The original order (H1 > H2 > H3) is replaced by H1 > H4 (timeouts only) > H2 > H5 > H3 > H6 > H7 > H8. H8 is latent (high impact if it happens) and is listed last because it has not fired.

### H1 (high, high): the 3 s wall-clock rerank budget cannot be met when pair latency rises under oversubscription

Status after verification: mechanism HOLDS, sub-claims WEAKENED. The budget and the one-pair-per-call structure are confirmed in the code. The statement that default threads and spinning are "the weak point" is contradicted by the only measurements the repo holds (below) and is demoted to an untested possibility.

Mechanism. The rerank deadline is wall clock (`rerank_populations.py:31-34`, `cross_encoder.py:67-68`) while the work is CPU bound. Each `session.run` scores exactly one pair: `_BATCH_SIZE = 1` (`cross_encoder.py:31`) and `score_until_deadline.py:24` passes a single text per `score` call. The budget is a fixed 3.0 s from the start of the rerank (`rerank_budget_s.py:5`), capped by `min(budget, client_deadline - 0.5 s)` in the service (`deadline_reranker.py:23-27`), and the deadline is checked only before a pair (`cross_encoder.py:67`). With load 286-305 on 16 cores, each pair waits for scheduler time, so fewer pairs fit in 3 s. The effect on pair latency is certain in direction and unmeasured in size: the backlog measured 64 pairs only up to load 112, and one pair at 2.6 s worst case at load 44-81.

What the repo already measured about the thread settings, and the earlier text got wrong. `batch_session_options.py:15-19` records that without spinning the reranker was 10-15% slower (load 13-16), which is why the query sessions keep spinning (the earlier sentence "spinning threads make this worse by burning slices" had no support and is withdrawn). Backlog `t-dfcba206` records `intra_op_num_threads=2` slower than the default (3.39 s against 2.38 s for 16 pairs) and ORT already at `ORT_ENABLE_ALL`. That the default intra-op pool is one thread per core is ORT documentation, not read in this session (unverified). Whether a parallel region is held up by its slowest thread under 18 runnable tasks per core is a plausible inference with no measurement behind it.

Evidence (n stated; see section 3).
- Partial rate by 10-minute bin on 12-08: 0 of 49 at 00 UTC up to 80% (28 of 35) at 20:20-20:30 UTC. Time of day does not separate H1 from any other hypothesis, because every hypothesis predicts more trouble when the machine is busy.
- Observations that do discriminate: (a) no association with query length inside the busy window (short queries 74%, long 46-57%), which argues against H4 as a cause of partial rerank; (b) no association with the stale-matrix flag (4 of 54 against 437 of 4564), which argues against H3; (c) retry volume is 14 calls of 4195 (H2 cannot move the aggregate); (d) within the same busy window, more neighbours within 5 s means more partial (44% at 0-2 others, n=140; 68% at 3-9 others, n=105), which fits shared-pool contention inside the service and does not fit pure external load alone, but time inside the window is a confounder.
- Candidate count: dense (32 pairs) is below auto (64 pairs) on 3 of 5 days, with small auto samples. Weak.
- `docs/evaluations/local-memory-comparison-2026-10-21.md:196-198` records every reranked call partial under load (a different run, load not in this review).
- Not excluded: starvation of the rerank by slow earlier stages gives the same warning (section 2.3). `steps[rerank].scored` is the only field that separates "slow pairs" from "no budget left", and it is not logged.

Confirm or refute. Collect, per call: `steps[rerank].scored`, `.ms`, `candidates`, and the system load at the time. Then run the reranker alone over the same 32 pairs under a synthetic load of 100 or more (a later measurement; I ran none). Refuted if `scored` is small only when the rerank started late, i.e. the budget was lost before the rerank, or if per-pair latency stays flat up to load 286.

Smallest fix. In order of cost:
1. First log `steps` and `elapsed_ms` (finding 1 of section 7); without it no fix for H1 can be judged.
2. Cut the candidate count for the hook (32 pairs to 16, rerank the top 8 per population). This trades a deeper rerank for a more reliable one and needs the retrieval evaluation (`docs/plans/2026-10-15-retrieval-prompt-and-rerank.md`) to re-check recall.
3. Thread cap or spinning off on the reranker: already measured slower at load 13-23, so repeat only at load above 100 and only if step 1 shows pair latency, not a lost budget, as the cause.

### H2 (medium, low-medium): the plugin retries a timeout and the first request keeps running in the service

Status after verification: the chain HOLDS and is now observed in the logs; the "amplifier" claim is WEAKENED. The retry fires on a timeout answer, because the CLI exits 1 and `read-answer.js:11` throws on any non-zero exit. The service is threaded (`context_server.py:15,22`, one thread per request, no cap), so the retry does not queue behind the first request. But the retry is rare (14 of 4195 calls over the window) and usually succeeds (12 of 14), so it salvages answers more often than it adds load.

Mechanism. The code does this chain, not an inference:
1. CLI waits 7 s and builds `service_timeout_response` (`run_context_cli.py:53-55`).
2. That response sets `index_status = unavailable`, so the CLI exits 1 (`service_timeout_response.py:22`, `run_context_cli.py:74`).
3. The plugin treats any non-zero exit as failure (`read-answer.js:11`), and `retrieve` retries after 1.5 s (`register.js:321-324`, `RETRIEVAL_ATTEMPTS = 2`).
4. The first request is still running in the service: the handler learns the peer left only when it writes (`context_request_handler.py:29-34`), and retrieval and embedding take no deadline.
5. So the service now runs request one's remaining work and request two together, which is the same overload that caused the first timeout.

The retry also makes one prompt block for up to roughly 16-21 s, though the plugin's own bound on the whole hook is not in this repo.

Evidence (n=22 timeouts, 5 days). The first pass called the burst evidence circumstantial because it could not tell retries from independent prompts. The log can: the query text is stored. 14 of 22 timeouts have a later line with an identical query 5.6-11.8 s after (7 s wait + 1.5 s pause + the second run). In 12 the service answered the retry; in 2 (12-01 19:00:36 and 19:00:37, 9606 and 7481 chars) it timed out again. So the five-in-a-minute burst on 12-01 is three distinct prompts, two of them retried. Of the 8 timeouts with no visible retry, 6 are short queries (under 110 chars; the retry may have been killed at 10 s and left no record). Counter-reading: the retry succeeded 12 times, mostly in under 5 s, for the same long text that took over 7 s the first time. That fits a transient stall in the service or on the machine, not an inherent cost of the query, and it means the retry is mostly useful.

Confirm or refute. Log, per CLI invocation, a start line with PID and a prompt hash, and compare with finish lines. In the service, log request start, deadline, and finish time to see work that finishes after the client left, and whether the orphaned first request slows the retry.

Smallest fix. Weigh before removing the retry (open backlog item `t-141efcb1` proposes treating `service_timeout` as final): in this window that would have dropped 12 answers that the retry delivered, in exchange for returning in about 7 s instead of up to 15-21 s on the 14 retried prompts. It is an owner decision on latency against answers, not a pure bug fix. A narrower option: retry only when the first attempt failed fast (spawn failure, exit under 2 s) and treat a 7 s `service_timeout` as final only if the owner prefers latency. Server side, independent of that decision: check the client deadline after embedding and before each retrieval pass, and return early (`DeadlineReranker` already does this for the rerank only).

### H3 (low-medium, low): refresh embed windows cause wasted matrix rebuilds

Status after verification: WEAKENED. The trigger is confirmed (`create_dense_generation_insert_trigger.sql:3-5`, `AFTER INSERT ON vectors`, also fired by `INSERT OR REPLACE`), and a discarded rebuild is confirmed in the code (`dense_matrix_holder.py:84-85`). But requests never wait for a rebuild: `current()` (`:50-61`) returns the old matrix at once with `dense_matrix_stale_rebuilding`, and `refresh()` only starts a daemon thread. H3 can cost CPU (and GIL time, unverified), not blocking. The log does not support it as a driver of the degradation: stale-flagged answers are not more often partial (4 of 54 against 437 of 4564), and none of the 277 calls from 20:20 to 20:50 UTC on 12-08, the window with the highest partial rate, carried the stale flag even though the refresh embed ended at 20:27 UTC and the refresh at 20:33. Stale answers occur at 1-3 per hour on ordinary days. The matrix file was saved at 21:27 local, so at least one rebuild installed. The original text below overstated this.

Mechanism. Every vector insert bumps the generation (trigger file in 2.7). During the refresh's embed stage the generation moves continuously. A rebuild started in that window reads about 130k vectors, builds string arrays, and is then discarded because the generation moved (`dense_matrix_holder.py:84-85`). `holder.current` and the 60 s watcher start another one as soon as the first thread ends (`:63-72`, `watch_dense_generation.py:18-28`). So each embed window can produce back-to-back full rebuilds that never get installed, while requests keep seeing `dense_matrix_stale_rebuilding`. Each rebuild is largely Python-level work in the service process (`fetchall` of about 130k rows, `b"".join`, `np.array([...], dtype=str)` at `build_dense_matrix.py:32,40-42`). I infer that much of it holds the GIL and delays every request thread in that process, but I did not verify this.

Evidence.
- Stale warnings appear in 50 answers across the window, in clusters (12-01 00:39-00:44, 12-08 19:10, 20:16-20:19).
- On 12-08 the refresh's embed ran 21:16-21:27 local (20:16-20:27 UTC) at 4.8 s per record at the end, and four timeouts landed at 20:21, 20:22 (x2) and 20:34-20:36 UTC (right after the refresh finished at 21:33:44 local).
- The 12-01 19:00 cluster (five timeouts in a minute) is followed by a stale warning at 19:13 UTC.
- Weakness: I do not have the refresh times for 12-01 19:00, and the match on 12-08 is within minutes, not seconds.

Confirm or refute. Log the start and end of each rebuild with its duration and whether it was installed or discarded. Compare request latency (once steps are logged) inside versus outside rebuild windows. Count discarded rebuilds per refresh.

Smallest fix. Debounce the rebuild: do not start one until the generation has been unchanged for about 60 s, or install a built matrix even if the generation moved on when only inserts happened (the discard exists for erases, per the comment at `dense_matrix_holder.py:81-83`; the counter cannot tell inserts from deletes, so the debounce is the smaller change).

### H4 (medium, medium): long prompts are embedded and tokenised in full, outside any budget

Mechanism.
- `context_hits.py:72` embeds the whole query. `embedder.py:22,121` allows 2048 tokens, so a pasted prompt costs a forward pass over up to 2048 tokens, with attention cost growing faster than linearly.
- The reranker caps the same query at 128 tokens (`cross_encoder.py:78`, `_max_len // 2` from `:21`), so the long tail of the prompt feeds the dense vector and nothing downstream.
- `cap_query_tokens` re-tokenises the full query for every pair (`cap_query_tokens.py:17`, called from `_forward` at `cross_encoder.py:78`, and `score_until_deadline.py:23-24` makes one call per pair), so a 33k-char prompt is tokenised 32 to 64 times per request.
- `LazyEmbedder.last` is a single shared slot (`lazy_embedder.py:22,34-37`). If another request embeds between the curated pass and the history pass, the long query is embedded again (inference; no lock protects the slot).

Evidence. 68% of `service_timeout` calls have a query over 1400 chars, against 24% of all calls (13 of 19, versus about 4.6 expected). The median timed-out query is 5.8k chars. Query lengths: p50 406, p90 4659, p99 15725, max 56113 chars. The partial-rerank rate shows no clear length trend, which suggests the effect is on time before the rerank, not on the rerank.

Counter-evidence. 6 of 19 timeouts are queries under 110 chars, so length alone does not explain them (H3 and H1 can).

Confirm or refute. Log `steps[curated].ms` (it contains the embedding for the first pass) against query length. Time `embedder.embed` for a 2048-token input on an idle machine and at load, once.

Smallest fix. Cap the query for embedding at a few hundred tokens (same head-slicing idea as `cap_query_tokens`). This changes retrieval quality, so it needs the evaluation set. Cheaper first step: cap once per request instead of per pair (memoise `cap_query_tokens` for the request, or cap in `rerank_populations`).

### H5 (medium, medium): start-up of the per-prompt CLI is unbudgeted and runs inside the hook's 10 s

Mechanism. The CLI timer starts after imports (`run_context_cli.py:34`, and the `stamp_serving` docstring says as much, `:14-16`). The hook's 10 s runs from process spawn. The 7 s service wait therefore leaves only about 3 s for Python, argparse, the import of every command module (`run_command.py:1-20`) and numpy. At load 18 per core that can take seconds (not measured). When it does, the hook kills the process before the CLI's own 7 s expires, and no query event is written. The comment at `run_context_cli.py:16-17` states the 7 s was chosen "leaving room for interpreter startup" without a measurement.

Evidence. Starts versus logged answers (section 3): 23% of starts in the 20 UTC hour left no record, 0 in 16-18 UTC. Some of those missing starts are NOT_A_PROJECT exits, which I cannot separate.

Confirm or refute. Time `atrium context --help` (imports only) at idle and at load 100+ once; log wall time per CLI invocation from the plugin side; log `started` event and `finished` event with the same id.

Smallest fix. Make the service wait `min(7, hook_timeout - elapsed_since_process_start - margin)` using process start time, or lower `_SERVICE_TIMEOUT_S` so a failure still arrives as an explicit answer inside the hook window. Longer term: import less in the `context` path (lazy-load the other commands).

### H6 (low-medium, low-medium): the post-rerank tail does per-request scans outside any budget

Mechanism. After the rerank, `retrieve_context.py:145-164` runs `linked_hits` (one query per candidate link, `linked_hits.py:28-34`), `read_retirements` (`retirement_chunks.sql`: every note row's text is tested with `LIKE '%retired:%'`; 6,879 note rows now), `read_supersessions`, `select`, `annotate_superseded`, `annotate_retired`. None checks the deadline. The only protection is a fixed 0.5 s margin (`finish_margin_s.py:3-6`) sized from a 0.2 s profile on 2026-10-18.

Evidence. Code only. The `retirement_chunks` scan repeats on every request and the result changes only when notes change.

Confirm or refute. Log `steps[links].ms` and a new post-rerank timer for the whole tail. Refuted if the tail stays under 0.2 s at load above 100.

Smallest fix. Cache `read_retirements` keyed by the index's note generation or the file mtime in the service. Raise the margin only if the tail timer shows a need.

### H7 (low-medium, low): SQLite and page-cache behaviour under memory pressure

Mechanism. Each request opens two fresh read-only connections (`serve_context_request.py:39`, `context_from_index.py:36`) with a small default page cache and relies on the OS cache for a 7.3 GB file. `PRAGMA busy_timeout = 30000` is set on read-only connections (`open_store.py:48`), longer than both client waits, so a lock-type stall would outlive the client. Dense ranking and the id lookup (`dense_matrix_hits.py:40-69`) read up to 120 rows of text per pass for 16 kept.

Evidence. None in the logs. WAL should not block readers (see section 5), the WAL file is 0 B (`~/.cache/atrium/index.sqlite3-wal`), and the budgeted lexical passes show only two exhaustion events.

Confirm or refute. Log per-pass `ms` and compare cold-start requests (first after a long idle) with warm ones; read `vm_stat` pageins during a slow call.

Smallest fix. In the dense-only branch, ask `dense_matrix_hits` for `limit` records rather than `depth` (`context_hits.py:49,73-79` passes 60 where 16 are kept, `:82-83`). Hold one long-lived read connection per worker if the cold-start measurement justifies it.

### H8 (low, high if it occurs): the in-process fallback is a cliff

Mechanism. When the service is absent, restarting (socket bound only after warm-up, `serve_context.py:41-56`), or returns `error`, the CLI retrieves in-process with a new reranker and no matrix (`run_context_cli.py:56-69`). The MCP adapter does the same with per-process models (`atrium_context.py:89-100`), and 32 MCP processes exist. The code comments cite about 14 s per cold call. The hook would time out, and the models would load once per process.

Evidence against it being a current cause. `in_process` count is 0 on every day in the window, and the service has run since 2026-11-30. I list it because the failure is severe and silent in the path: a service restart during a busy hour would hit every prompt at once.

Confirm or refute. Watch `served_by` after the next service restart. Smallest fix: bind the socket before warm-up and answer `service_starting` so clients return an explicit notice, not a cold scan; or keep the previous process serving until the new one is ready.

## 5. Ruled out by the code and the logs

- **Model loaded per call.** Both models are resident in the service (`serve_context.py:43-53`, `lazy_embedder.py:26-32`, `cross_encoder.py:88-93`), and MCP processes call the service first (`atrium_context.py:76-88`). Per-call loads happen only on the in-process path, which has not run since 2026-10-27 in the query logs.
- **Each hook session loading its own model and using all cores.** The hook spawns a CLI process that does not run ONNX unless it falls back. ONNX threads exist in one process, in two pools. The oversubscription that remains is inside the service (many request threads on two shared pools, H1) and against other processes on the machine, not hook processes multiplying pools.
- **FTS5, OR expansion, rarity ordering, long-query term explosion as the hook-path cause.** The hook path uses lane `dense` (`retrieval-argv.js:10`, `user_prompt_context.py:149`), and `context_hits.py:50-62` skips lexical retrieval for any lane but `auto`. For lane `auto` (6% of calls) the passes are bounded by CPU-time budgets (`ranked_hits.py:52-58`, 3000 ms and 1200 ms from `lexical_hits.py:21-22`), the term cap is 128 (`query_terms.py:12`), and the broad pass keeps the 32 rarest terms (`selective_expression.py:20,33`). The log shows `lexical_budget_exhausted` twice on 12-08 and never on the other days.
- **Dense matrix built per call.** It is cached in memory and on disk (`dense_matrix_holder.py:33-48`, `save_dense_matrix.py:11-29`), and a stale matrix is served while a background rebuild runs (`:50-61`). The cost is the rebuild churn in H3, not a per-call build.
- **A writer blocking the reader through the SQLite lock.** Reads use WAL and `mode=ro` (`open_store.py:17-22,47-48`), the dense snapshot is one read transaction (`build_dense_matrix.py:22-30`), and the backlog's controlled probe showed a second writer, not a reader, hits `database is locked` (item `t-47cee660`). I did not rule out disk I/O contention with the refresh's writes.
- **Silent NaN or zero vectors.** Validated at embed, matrix build, matrix load, ranking and rerank (section 2.8), CPU provider only. No `semantic_unavailable_lexical_fallback` warning in the window, so no such failure reached an answer.
- **Early stage starving the rerank as the usual cause of a partial answer.** `rerank_unavailable_fused_order` (nothing scored) appears 3 times in the window against 600+ partial answers, so the rerank usually starts with budget and runs out inside it. Starvation by a slow earlier stage would show as that warning, or as a very small `scored` count; I cannot see `scored` in the log (section 6).
- **Partial order being poor.** The interleave and logit reorder keep the best fused candidates of both populations first (2.4). The loss is depth.
- **Service failure as a current cause.** The 739 `Truncation error` lines are from before the last restart (the log has not been written since 2026-11-30), and `fcf1c04` (2026-10-18) caps the query. No `in_process` since 2026-10-27 means no failure path is falling back now.
- **Fusion weights.** The brief's 70/30 RRF is not what the hook path runs (no fusion, section 2.1). Weights are not a load factor.

## 6. What cannot be decided without measurements

- How many of the 32 or 64 pairs get scored, and how long one pair takes, at load 286. `steps[rerank].scored` and `.ms` exist in the response (`rerank_populations.py:35-42`) and are not stored. Nothing here shows whether H1 is mostly thread contention or mostly too many pairs.
- Time per stage in any slow call, in particular embedding versus dense ranking versus the post-rerank tail. `steps` carries `ms` for history, curated and links, but not for embedding or the tail, and nothing stores them.
- Whether the hook is killed at 10 s before the CLI's own timer fires, and how long CLI start-up takes under this load.
- Whether timeout clusters coincide with rebuilds (H3) or with plugin retries (H2). The log has neither a rebuild event nor a start-versus-finish pairing.
- The effect of `intra_op_num_threads` and spinning at load above 112. The backlog measured up to 112 and I observed 286.
- Whether ORT memory-maps the model files, and how much page cache the 7.3 GB index keeps at this memory pressure.
- Whether the GIL is the mechanism by which a rebuild stalls request threads (H3 claims it by inference).

## 7. Actionable findings

1. **Log what is already computed.** Add `elapsed_ms`, `steps` (history, curated, links, rerank `scored`/`ms`/`candidates`) and a request id to the query event. Evidence: `query_event.py:19-37` drops them while `stamp_serving.py:18-19` and `retrieve_context.py:147-156` compute them. This is also exactly the "smallest step" in backlog item `t-dfcba206`, still open since 2026-11-06. Next step: extend `query_event` and read the log after a busy hour.
2. **Make failed attempts visible.** CLI starts with no record: 147 of 1015 on 2026-12-08 (23% in the 20 UTC hour). Evidence: `run_command.py:129` writes the lane event before the run and `run_context_cli.py:72` writes the query event after. Next step: write a started line and a finished line with one id, and have the plugin log its own wall time and kill reason.
3. **Stop the retry on `context_service_timeout`.** Evidence: `service_timeout_response.py:22` sets `unavailable`, `run_context_cli.py:74` exits 1, `read-answer.js:11` throws, `register.js:321-324` retries. Next step: skip the second attempt when the answer's warnings include `context_service_timeout`, in `plugins/atrium-context/hooks/register.js`.
4. **Debounce the matrix rebuild during refresh.** (Demoted by the verification of H3: requests never wait for a rebuild and stale-flagged answers are not more often partial; this saves CPU, it does not explain the degradation.) Evidence: per-row generation trigger, `dense_matrix_holder.py:84-85` discards a rebuild that the next insert outdated, and `:63-72` plus the watcher restart it. Next step: start a rebuild only after the generation is stable for 60 s, and log rebuild start, end and outcome.
5. **Cap or reuse the long query.** Evidence: p90 4659 and max 56113 chars; the embedder takes 2048 tokens (`embedder.py:22`); `cap_query_tokens` runs per pair (`cross_encoder.py:78`). Next step: cap once per request first (no quality change), then evaluate an embedding cap.
6. **Measure the reranker's thread settings at the load that matters.** (The verification of H1 withdrew the claim that spinning makes this worse: `batch_session_options.py:15-19` records the reranker 10-15% slower without spinning, and the backlog records `intra_op_num_threads=2` slower than the default. Only a measurement above load 112 can reopen it.) Evidence: no thread setting in `cpu_session_options.py`; backlog thread tests stop at load 16 and rerank tests at 112; load today is 286. Next step: when the machine is idle enough to run a controlled synthetic load, run the 32-pair test for the matrix in H1 and decide in item `t-dba4a732` (it currently covers only the embed stage).
7. **Check the client deadline between retrieval stages.** Evidence: only the rerank honours it (`deadline_reranker.py:23-27`); the backlog audit says the lexical passes ignore it. Next step: raise `TimeoutError` after embedding and before each pass when `time.monotonic() > deadline - margin`.
8. **Fix the dense-lane over-fetch.** Evidence: `context_hits.py:49` fetches 60 while `:82-83` keeps `limit` (16 for the hook), and `dense_matrix_hits.py:40-69` reads text for up to 120 ids per pass. Next step: pass `limit` for the dense-only branch.
9. **Memoise `read_retirements` in the service.** Evidence: `retirement_chunks.sql` scans every note chunk per request. Next step: cache by note generation.
10. **Rebuild window for the service restart.** Evidence: socket bound after warm-up (`serve_context.py:41-56`) and a cold in-process path with models and an index scan (`run_context_cli.py:56-69`). Next step: bind first and answer an explicit "starting" status.

## 8. Limits of this review

- Nothing was executed against the system, so every latency in this document comes from the backlog, the code comments, or the logs.
- The query logs cover completed answers only (section 3), and their timestamps are write times.
- The correlation of timeouts with the refresh and with partial rates is circumstantial. Load average was observed only at one moment (21:42 local).
- I read no test files and did not review the evidence-selection or rendering code beyond the lines cited.

## 9. Verification pass (2026-12-08): incomplete

A second, adversarial pass re-derived the log statistics independently and attacked each hypothesis against the code. It stopped at about 22:00 local when the account hit its usage limit, after editing this document but before writing this section. What it finished, as visible in the text above:

- Section 3: every row re-derived, with n, at the first pass's cutoff (20:42 UTC) and again at 20:50 UTC. The window omits 2026-12-04 to 12-06 (366 lines) without a stated reason.
- H1: mechanism HOLDS (wall-clock 3 s budget, one pair per `session.run`), the thread and spinning sub-claim WEAKENED and withdrawn.
- H2: chain HOLDS and is observed (14 of 22 timeouts retried with the same text 5.6-11.8 s later; 12 of 14 retries answered), amplifier claim WEAKENED (14 of 4195 calls).
- H3: WEAKENED (requests serve the old matrix; no association of the stale flag with partial answers).
- New ranking: H1 > H4 (timeouts only) > H2 > H5 > H3 > H6 > H7 > H8.
- Section 2.1: lexical passes reachable from the hook when a scope has no vectors (about 0.7% of dense calls).

Not re-verified (first-pass text, treat as unconfirmed): H4-H8, section 5 (ruled out), section 6, and the citations and next steps in section 7 except where annotated. Finding 3 (stop the plugin retry on `context_service_timeout`) was independently confirmed by the verification of the design document `docs/designs/context-timeout-step-capture.md` and is in the backlog; finding 1 is the open step of the timeout-capture backlog item. The remaining findings wait on a completed pass, recorded as one backlog item.

## 10. Verification completed on 2026-12-26

This pass checked the mechanisms and the proposed changes against the working tree. It used synthetic requests and did not repeat the live load or log study. The historical rates in section 3 remain observations from that window.

| Hypothesis | Finding and evidence |
| --- | --- |
| H4 | Repeated work confirmed. The embedder takes the question with a 2,048-token ceiling. Scoring one pair at a time used to repeat the query cap for every pair. `CrossEncoder.score` now reuses the capped query within a thread for the same query and deadline. This leaves both token limits and scoring order unchanged. The effect of query length on live timeouts is still unknown. |
| H5 | Missing events cannot establish how many processes were killed. `run_context_cli` starts its clock after imports, and invalid projects can exit before a query event. The service now records start and end under the same request ID, including broken pipes. A process killed before contacting the service remains outside that measurement. |
| H6 | The repeated scan was real. `retirement_chunks.sql` tests note text, and `linked_hits` still follows bounded targets. `RetirementCache.read` reuses a snapshot only while the note generation matches. Legacy stores bypass caching. Deadlines now carry through retrieval, including progress checks in `ranked_hits`. A blocking native call can still overrun. |
| H7 | The two read-only opens in `live_dense_generation` and `context_from_index` are real. WAL permits concurrent readers but cannot rule out every lock wait, page fault or disk stall. No paging evidence was collected. `context_hits` now requests the candidate limit for dense-only retrieval and retains fusion depth for hybrid retrieval. |
| H8 | A missing service or explicit error can still cause a cold scan. A timeout does not retry in-process. `serve_context` now binds before matrix and model preparation, so clients can wait within their existing budget while the service starts. A queued request carries its original deadline. |

Section 5 overstates several exclusions. Models and the matrix are resident on the normal service path. Dense-only retrieval avoids lexical work while vectors are present and the model works. Missing vectors and model failures can route to words. A stale matrix can serve during a rebuild. A partial rerank preserves a scored prefix, which alone cannot establish answer quality. Completed answers cannot exclude failed requests, and validation of vectors cannot rule out model-loader errors. The evidence still gives no reason to change fusion weights or runtime thread settings.

Findings 1 and 2 share the timeout capture work. Findings 5 and 7–10 were recorded separately and covered by `tests/test_context_work_limits.py`, `tests/test_context_timeout_trace.py` and `tests/test_context_retirement_cache.py`. The timing test delays a single curated pass beyond the client wait and checks that the journal retains the pass, reports a dropped reply and skips history. It proves attribution under a controlled delay. It does not identify the cause of the historical incident.

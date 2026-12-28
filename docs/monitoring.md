# Monitor an Atrium index

Start with the same [state and instance](operations.md#where-state-lives) as the client that saw the problem.

```sh
atrium status
atrium doctor --json
```

Status shows record counts by source, the age of the archive and latest content, and warnings from the refresh job. A successful status command can still print a broken check. Doctor returns exit 1 if any check is broken. Read the individual checks even when it exits 0. Doctor can inspect local Claude Code settings for prompt retrieval and probe a configured hosted server. A passing prompt check also covers the case where no Claude Code profile exists.

| Symptom | What to check |
| --- | --- |
| A note appears but a chat does not | Check the selected archive and the project filter. A notes import updates the refresh stamp even when the archive is missing. |
| `instance_unresolved` | Check the machine's default pointer. The warning becomes a broken check when the pointer file leads to no instance, or when an instance is selected while an older index in `~/.atrium` would answer other callers. |
| `refresh_stale` or `refresh_dead` | The refresh stamp is more than two or six hours old, respectively. Check the pipeline receipt and job log. |
| A shared page looks old | Check `refusedPulls`. A fast-forward failure can leave the last local version indexed. |
| Summaries are missing | Compare the intended and indexed counts. Inspect the active recipe and exclusions before repeating a synthesis pass. |
| Context returns `erasure_unfinished` | [Finish the erasure](operations.md#apply-an-erasure) or rebuild a restored index before serving it. |

## Identify the reader

Run `atrium status --json` to check the selected instance without fetching credentials or contacting the server. `reader.configured` is `hosted` or `local`. An explicit `ATRIUM_STATE` selects local retrieval. `reader.localIndexPresent` tells you whether a local index file exists. A present file still has to pass the normal checks before it can answer.

Without a local index the JSON contains only `reader`. Exit 0 means a hosted reader is configured. Exit 1 means the selected reader requires a missing local index. To check whether the server answers, run plain `atrium status` on a hosted-only computer or use `atrium doctor --json`. The refresh job still requires a local index. `status --publish --json` prints exactly the published document.

For a specific `atrium context` request, compare `route.configured_reader` with `served_by` (`hosted`, `service`, `in_process` or `service_timeout`). Check `index_status` to see whether retrieval succeeded. `route.local_index_present` shows whether this computer has a fallback file. `route.fallback_reason` explains a switch from hosted to local retrieval.

| Reason | What happened |
| --- | --- |
| `hosted_lane_unsupported` | Context needs the local substring lane. Hosted search supports only the automatic lane. |
| `hosted_limit_exceeded` | Context requested more than 20 results. |
| `hosted_max_chars_exceeded` | Context requested more than 40,000 evidence characters. |
| `hosted_unavailable` | The configured server or its credentials could not supply a usable answer. |

If `--project` points outside a repository, `atrium context` reports an argument error on standard error and exits 2 before emitting a route. Choose a directory inside the project repository.

`atrium search` reports its route and any warnings on standard error. If the hosted reader cannot answer and there is no local index, search reports `served_by=unavailable` and exits 1. Hosted search caps results at 20. Both hosted clients send at most 4,000 query characters. A `hosted_query_truncated` warning means the final part of the question was omitted. Move essential terms earlier or shorten the question and retry. Hosted context includes `route.query_chars_requested` and `route.query_chars_sent`. The separate `truncated` flag describes evidence.

`reader.sourceAgeSeconds` in status and `freshness.source_age_seconds` in context remain `null` when the age of the applied source is unknown. A local refresh stamp, an evidence date and a server sync acknowledgment each measure a different event. `hosted_sync_stale` means the latest recorded sync was at least three hours ago. Even a recent sync cannot establish source age. Older servers leave that age unknown too.

## Diagnose incomplete retrieval

Look for the `rerank` entry in `steps`. Compare `scored` with `candidates` before interpreting a low score. The count includes `reused` records that share exact text with a scored record in the same request. The records retain separate identities and provenance. Older readers may omit these diagnostics.

| `stop_reason` | Interpretation |
| --- | --- |
| `empty` | Neither population supplied a candidate. No model call was needed. |
| `complete` | Every candidate has a score. |
| `deadline` | The time budget ran out before all pairs could be scored. |
| `model_error` | A model call failed. |
| `invalid_score` | A call returned a malformed or non-finite score. |

With partial scoring, unscored records retain their fused order behind the scored head. A warning identifies that tail. If scoring fails before the first result, check for `rerank_unavailable_fused_order`. An interrupted search cannot establish that the answer is absent. See [Find gaps](retrieval.md#find-gaps).

Hosted context includes queue time in its deadline. Expired waiters leave the queue, and the server records a timeout if retrieval or response preparation finishes too late. A native inference already in progress can still finish after its budget. Measure actual end-to-end time separately from the rerank step.

## Read status files from a dashboard

For frequent checks, read the files in `<state>/status/`. Doctor can cost minutes and substantial memory on large stores. The refresh job publishes its reports even after a failed stage when possible. Check `writtenAt` in case a writer could not finish.

Each writer publishes a version 1 JSON document with `schemaVersion` and `writtenAt`. It writes a temporary file in the same directory, flushes it with `fsync`, renames it and syncs the directory. The documents carry counts, names, times and status codes. They omit record text and paths.

### refresh.json

The refresh job runs `status` with `--publish` near the end. Check these fields in the report.

- `records.total` and `records.bySource`.
- `archive`, `refresh` and `content` timestamps in `at`, with `ageSeconds` measured when written. The archive also reports existence and size when available.
- `pipeline` with the finish time and failed stages, or `null` without a receipt. `refusedPulls` maps shared providers to reasons.
- `populations` with `model`, `listed`, `records`, `episodes`, `intended`, `indexed`, `excluded` and `forgotten`. The active recipe determines which summaries to serve. Excluded automation does not count towards `intended`. The difference between `intended` and `indexed` shows what is missing.

### synthesis.json

A completed `synthesize` pass writes `lastPass` with `producer`, `startedAt`, `finishedAt`, `conversations`, `synthesized`, `skipped`, `failed`, `deferred` and `trivial`. A dry run does not publish this report.

`deferred` counts conversations that quota or a full worker queue left unattempted without a record for the current revision. Conversations already recorded at that revision count as skipped instead. `trivial` counts tool notices that did not warrant a summary. A killed process may leave an older report in place.

### doctor.json

The refresh job calls `doctor` with `--publish` after publishing status. The file adds `writtenAt` to the JSON report. Each entry in `checks` has `name`, `ok`, `severity` and a fixed `code`. An individual check has `ok` set to true only for a healthy result. The overall `ok` stays true for warnings and becomes false for a broken check.

## Read the refresh receipt

[The refresh script](../bin/atrium-refresh) writes `<state>/pipeline.json` beside the status directory when a pass reaches a stage. In this example, the page import failed and embedding finished.

```json
{"complete": false, "finished_at": 1790000000, "stages": {"export": 0, "import": 0, "ingest": 0, "ingest-synthesis": 0, "ingest-pages": 1, "embed": 0}}
```

`stages` lists exit codes in run order. A page failure still lets embedding run. Other failures stop the pass, so later stages are absent. `complete` requires every recorded exit code to be zero. `finished_at` uses Unix seconds.

Status and doctor warn about a failed stage, a damaged receipt or a stale complete pass. A missing file is allowed for custom refresh jobs. A separate import can move the refresh stamp without changing the receipt.

## Inspect summary jobs

These commands read the registry and scheduled job logs. They print JSON with `schemaVersion` set to 1 and a `writtenAt` timestamp.

```sh
atrium synthesis passes --json
atrium synthesis recent --json
```

### Passes

The `passes` view reads the tail of `<registry>/synthesis.log`, newest passes first. Set `--limit` to change the number shown. Each entry gives the lane, producer, model, start and finish times, duration in seconds, exit code, state and available tallies.

A clean exit is `ok`, exit 124 is `timeout`, exit 137 is `killed` and other nonzero exits are `failed`. A start followed by another start with no end is `interrupted`. A final unmatched start appears as `running`. Check the timestamp before assuming the process is still alive.

The report includes `lastPass` and `unsuccessfulStreak`. During a pass, `progress` reads `synthesis-pass.log` for conversation, completion, failure and summary counts. It omits failure text. The wrapper log can reveal a pass that timed out before it could update `synthesis.json`. A historical check took about 0.1 seconds. The running pass log is read in full, so cost depends on its size.

### Recent records

The `recent` view selects the newest files by modification time. Adjust `--limit` for the number of records and `--days` for the daily window. It lists the registry once, opens the selected records and reads the files in the window for UTC daily counts of records and tokens. A historical run over 76,000 records took 2 to 6 seconds. Avoid polling this view.

Each item includes `jobKey`, `kind` (episode or session), source, conversation and episode IDs, event count, session window, `authoredAt`, `writtenAt`, requested and resolved models, input and output tokens, `durationMs`, `mapChunks` and counts of worker results, facts and open ends. Newer records can carry `synthesized_at` and `duration_ms` covering producer calls for that episode. Older records fall back to file time and a null duration.

### One record

The `show` view takes `--job-key` with a 32-character lowercase hexadecimal registry key. It returns metadata and a `content` object containing the title, summary, facts and open ends. Only this view prints synthesized text. Restrict access to it separately.

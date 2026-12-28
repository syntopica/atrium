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

# Default instance: an installed atrium finds its instance without help from the caller

Status: implemented locally and tested with synthetic instances, 2026-12-26.
The original diagnosis and design below describe the pre-change baseline.
See the implementation outline for the delivered behavior and checks.

Backlog item: "Give an installed atrium a default instance that does not depend
on the caller environment" (`t-f3025c76-8970-4976-9b42-9cf4da49eb37`, type bug,
priority normal).

## Problem

The backlog item's evidence, quoted:

- "Office Mac, 2026-11-24: ~/.local/bin/atrium was a wrapper exporting
  SYNTOPICA_DATA=~/wiki. uv tool upgrade atrium (run by RocketUpdater) replaced
  it with the uv entry point. From then on every caller without the variable
  failed: the atrium-context plugin runs atrium context with the Claude Code
  process environment and got exit 1 in a repository (index not found), shown as
  Retrieval failed or timed out twice; atrium record-session answered no pending
  checkpoint. With SYNTOPICA_DATA set the same commands answer in about 1 s."
- "Worked around on that Mac with SYNTOPICA_DATA in ~/.zshenv and in the env
  block of ~/.claude/settings.json. The MCP server, the Stop hook and the
  LaunchAgents already carried the variable; the plugin, the SessionStart recall
  hook and the SessionEnd refresh hook did not."
- "Also misleading: record-session exits 3 with no pending checkpoint when the
  real cause is that no instance was resolved."

Done when: "A machine installed per the documented steps keeps answering atrium
context and record-session after uv tool upgrade atrium with no SYNTOPICA_DATA
in the caller environment, or the install step that sets the variable for every
caller is documented and checked by doctor".

The root cause is that the instance is chosen only by the caller's environment
or working directory, and the one thing that pinned it on the owner's machines
was a shell wrapper outside the package, which an upgrade replaces.

## Current behaviour

### The resolution chain

All path resolution goes through one chain, most explicit first
(`atrium/state/state_directory.py:16-35`):

1. `ATRIUM_STATE`, the state directory itself (`state_directory.py:29-31`).
2. `instance_directory`: `SYNTOPICA_DATA` (`atrium/state/instance_directory.py:15-17`),
   then the nearest ancestor of the working directory holding
   `syntopica.config.json` (`instance_directory.py:18`). The upward walk stops
   at the first directory with a `.git` entry that is not itself an instance
   (`atrium/state/find_data_directory.py:16-22`), so any ordinary repository
   yields no instance.
3. If an instance was found, `<atrium.path>` of its config, default `atrium/`
   (`state_directory.py:33-34`, `atrium/state/read_section_path.py:16-21`).
4. Otherwise `~/.atrium` (`state_directory.py:35`).

The caller never learns which step answered. Other paths follow the same
instance but have their own, different, fallbacks:

- Archive: `<conversations.path>/archive.jsonl`, else
  `~/.local/share/rocket-agents/conversations/archive.jsonl`, a different legacy
  location from the state one (`atrium/state/archive_path.py:27-31`).
- Forget ledger: `ATRIUM_STATE/forget/ledger.jsonl`, else the instance's
  `forget.path`, else `~/.atrium/forget/ledger.jsonl`
  (`atrium/forget/forget_ledger_file.py:21-27`).
- Synthesis registry: `<state>/synthesis` (`atrium/synthesize/default_registry.py:10`).
- Pending-checkpoint directory: `<state>/session-record`
  (`atrium/session/find_pending_checkpoint.py:26`).
- Workspace aliases: `<state>/<aliases file>` (`atrium/ingest/workspace_aliases.py:35-36`).

### Where the chain is evaluated, per entry point

- CLI: `main` resolves `state_directory()` and `archive_path()` once, from the
  process environment and cwd, and passes them down; `--index` defaults to
  `<state>/index.sqlite3` (`atrium/cli.py:18-21`,
  `atrium/cli_parser/build_parser.py:39`).
- MCP server: `INDEX` is computed when `served_index` is first imported, from
  `ATRIUM_INDEX` or the same chain, with the MCP process's own environment and
  cwd (`atrium/adapters/served_index.py:11-15`); the adapters call
  `state_directory()` per request (`atrium/adapters/atrium_context.py:51`).
- Resident context service (`atrium serve-context`): the same CLI chain, and
  its socket path derives from the state directory
  (`atrium/commands/run_command.py:135-138`, `atrium/serve/serve_context.py:27`).
  A client resolving a different state directory does not find the service and
  falls back to a cold in-process retrieval (`atrium/context/run_context_cli.py:52-69`).
- `atrium context`: the response carries a `configuration` block built by
  `context_configuration` (`atrium/context/context_response.py:21`). That
  function does not call `instance_directory`; it repeats the chain with its own
  code and without `.resolve()` (`atrium/context/context_configuration.py:20-24`).
  Its status `legacy_default` (no instance found) is not turned into a warning;
  only `invalid` and `missing` are (`context_response.py:24-25`).
- Missing index: a read-only open raises `FileNotFoundError("no index at ...; run
  atrium ingest first")` (`atrium/store/open_store.py:41-43`). A write open does
  the opposite: it creates the parent directory and an empty index
  (`open_store.py:52-53`), so a writer command with no instance silently
  creates `~/.atrium/index.sqlite3`.
- `record-session`: resolves the pending checkpoint under `<state>/session-record`
  (`find_pending_checkpoint.py:26-28`); when the directory is not there it
  answers `no pending checkpoint '<id>'` with exit 3
  (`atrium/session/resolve_pending_checkpoint.py:25-27`). The message names
  neither the state directory searched nor the reason. This is the misleading
  message the backlog item describes.
- `atrium curate-propose` is the only command that reports "no instance"
  (`atrium/curate/run_curate_propose_cli.py:35-37`).
- Doctor: `entry_point_health` checks that `atrium` is on a login PATH and the
  MCP entry point exists (`atrium/doctor/entry_point_health.py:46-65`); nothing
  checks which instance a caller with an empty environment would reach. The
  check list is `atrium/doctor/run_doctor.py:40-47`. On a machine resolving to a
  missing `~/.atrium` index the doctor fails at `open_store(..., read_only=True)`
  (`atrium/doctor/run_doctor.py:68`), with the generic error.

### The hooks, scripts and plugins

- `bin/atrium-refresh` requires `SYNTOPICA_DATA` and aborts without it
  (`bin/atrium-refresh:17`); `bin/atrium` only execs the checkout's venv script
  and sets nothing (`bin/atrium:5-6`).
- The `syntopica schedule` LaunchAgents set `SYNTOPICA_DATA` explicitly for the
  refresh and the context service
  (`~/p/syntopica/syntopica/launch_agents.py:23,33`).
- The Stop hook finds `atrium` on PATH and runs `atrium session-stop` with the
  inherited environment (`hooks/claude-code/stop-record-episode.sh:9-14`); the
  README registers it with an inline `SYNTOPICA_DATA=/path/to/instance` prefix
  (`README.md:104-108`). The same prefix is documented for the prompt hook
  (`README.md:126-130`) and the Codex hook (`README.md:241-243`).
- The SessionStart recall hook calls `atrium recall --cwd "$cwd"` with no
  variable (`plugins/atrium-codex/hooks/session-start-recall.sh:39-40`), and
  its comment says "the wrapper pins the instance" (`:22-25`), which is the
  assumption the upgrade broke. The README's registration for it carries no
  prefix: the registration documented in the script's own header is
  `bash /path/to/atrium/hooks/session-start-recall.sh`
  (`plugins/atrium-codex/hooks/session-start-recall.sh:8`).
- The prompt hook runs `atrium context ...` with the inherited environment
  (`plugins/atrium-codex/hooks/user_prompt_context.py:144-158`); the Claude Code
  mod `atrium-context` runs `retrievalArgv` through `$.process.run(argv, { cwd, timeoutMs })`
  (`plugins/atrium-context/hooks/register.js:313`,
  `plugins/atrium-context/hooks/retrieval-argv.js:8-11`). Whether that process
  inherits the Claude Code environment or a reduced one I did not verify; the
  backlog item says it inherits it.
- The SessionEnd hook only runs `launchctl kickstart` of the refresh job
  (`hooks/claude-code/session-end-refresh.sh:11`); it resolves no instance
  itself, so its outcome depends on the LaunchAgent that is kicked. It kicks the
  label `dev.syntopica.atrium-refresh`, which is what `syntopica schedule`
  installs; the agent installed on this Mac is `com.cristian.atrium-refresh`, and
  `~/.claude/settings.json:363` registers a different script
  (`~/.claude/hooks/atrium-refresh-on-session-end.sh`, not read).
- Codex's `instance_data()` reads `SYNTOPICA_DATA` from the hook environment, then
  from `mcp_servers.atrium.env` in `~/.codex/config.toml`
  (`plugins/atrium-codex/hooks/instance_data.py:9-24`); it exists only so the
  usage hook recognises instance notes (`plugins/atrium-codex/hooks/brain_use.py:98`)
  and does not change what the CLI resolves.
- The README says the CLI "must already resolve the intended private instance"
  (`README.md:200`), documents the chain (`README.md:342-357`) and recommends
  `uv tool install ...#egg=atrium[mcp]` for a PATH install (`README.md:48-50`).
  That install has no instance of its own.

### What I observed on the hub Mac today (2026-12-08)

- `~/.local/bin/atrium` is a symlink to
  `~/p/dotfiles/bin/atrium/atrium` (readlink), a script whose
  header says "The instance is pinned here so a call from any directory serves
  the wiki's state; the engine would otherwise fall back to ~/.atrium outside an
  instance" and which defaults `SYNTOPICA_DATA` to `$HOME/p/wiki` (line 11).
  `~/.local/bin/atrium-refresh` is likewise a symlink into dotfiles. Atrium is
  not installed as a uv tool on this Mac (`~/.local/share/uv/tools` has no
  `atrium`), so the backlog's `uv tool upgrade atrium` replacement cannot happen
  here as it did on the office Mac; the pin here lives in a git-tracked dotfiles
  file instead. The failure in the backlog item is a property of any machine
  whose entry point is replaced or never was this wrapper.
- The LaunchAgents installed here are the owner's own
  (`~/Library/LaunchAgents/com.cristian.atrium-refresh.plist` and
  `com.cristian.atrium-context.plist`). A search of those two and the synthesis plist for `SYNTOPICA` found no
  match, and the context one runs `exec $HOME/.local/bin/atrium serve-context`
  (line 11). They depend on that wrapper (or on the dotfiles script's own default
  at `~/p/dotfiles/bin/atrium/atrium-refresh:34`), not on the
  plist environment, which is what the backlog says the office Mac had
  ("LaunchAgents already carried the variable"). This Mac would break the same
  way the office Mac did if the wrapper were replaced.
- `~/.atrium` exists here with `index.sqlite3` (about 240 KB, last modified
  2026-12-07 13:25:46), `lane-usage/` (modified 2026-12-08 13:09) and
  `last-refresh` (2026-12-08 13:17:09); the real instance state is
  `~/p/wiki/atrium`. The first draft cited an `index.sqlite3-shm` "touched this
  evening" as proof of a live writer. That is not evidence: any read-only open
  of a WAL database touches the `-shm` file, and it was touched again at 21:49 by
  this review's own `sqlite3 -readonly` query. The write evidence is the other
  three files.
- Who writes it (read-only evidence, not proven): the stray index holds 6
  `synthesis` records, the newest authored 2026-12-07T12:25:46Z, the same minute
  as the file's mtime. Today's `lane-usage/2026-12-08.jsonl` holds 60 events in
  eight minutes (12:09:09 to 12:17:09 UTC): `mcp.context` 30, `cli.recall` 20,
  `cli.search` 10, and `last-refresh` was written 0.05 s after the last one. The
  round counts, the bursts on two days and the repository's last commit at
  13:15:53 today all point at the test suite run from `~/p/atrium`:
  `tests/conftest.py` isolates only `ROCKET_AGENTS_CONVERSATION_STATE`, many
  tests call `main(...)` without setting `ATRIUM_STATE` or `SYNTOPICA_DATA` (for
  example `test_noop_refresh.py`, `test_note_ingest.py`, `test_embed_progress.py`
  have no such line), and a working directory inside this repository resolves to
  no instance (`find_data_directory.py:20-21`), so `state_directory()` returns
  `~/.atrium`. `run_command.py:49-59` stamps `last-refresh` after every
  `ingest-notes`. Real entry points were checked by reading and look ruled out:
  the Claude Code MCP registrations in `~/.claude.json` and
  `~/.claude-<profile>/.claude.json` and the Codex one in `~/.codex/config.toml`
  carry `SYNTOPICA_DATA`; the SessionStart recall hook, the prompt hook and the
  plugin call `atrium` on PATH, which is the pinning wrapper here; the Stop hook is
  registered with an inline `SYNTOPICA_DATA` (`~/.claude/settings.json:218`);
  the three LaunchAgents go through the wrapper. A process list taken once shows
  no atrium process other than the resident `serve-context` (resolving through
  the wrapper) and the synthesis job. What was not checked: the Codex hooks'
  environment and any ad hoc terminal session.
- `~/.config/atrium/` does not exist.

### Recent related changes

`3ee2b1f` moved the index and registry into the instance's data directory,
`e2eeb31` the archive, `0495aa5`/`b145419` touched refresh stamping and doctor
(`git log --oneline -- atrium/state ...`). Nothing since changed the fallback to
`~/.atrium`, which is why the wrapper was load-bearing.

## Design

Smallest change that satisfies the first half of the done-when: a per-machine
default-instance file, read as the step between "enclosing instance" and
`~/.atrium`, plus a doctor check that proves a caller with an empty environment
resolves the instance. The variable keeps working and keeps winning.

### New resolution order

1. `ATRIUM_STATE` (unchanged).
2. `SYNTOPICA_DATA` (unchanged).
3. The instance enclosing the working directory (unchanged).
4. **New:** the default instance file.
5. `~/.atrium` (unchanged, now reachable only on a machine with no instance).

The default instance file is `~/.config/atrium/instance`, always under
`Path.home()` and never under `XDG_CONFIG_HOME`: one line, an absolute path (a leading `~` is
expanded) to a data directory. It is per machine and never synced, because the
two Macs keep the instance in different places. It is read only when a
directory containing `syntopica.config.json` is named; a missing file, an
empty file, a relative path, a path that does not contain
`syntopica.config.json`, or an unreadable file all count as "no default" and
resolution falls to step 5, as today. (A silent fall-through is deliberate:
resolution must not raise in a hook. The doctor check below is what reports it.)

This fixes the backlog's failing case: a call inside an ordinary repository
(step 3 returns nothing because the walk stops at `.git`) now reaches the
instance, from every caller, with no environment.

### Files

Changed:

- `atrium/state/instance_directory.py`: after `find_data_directory(...)`
  (line 18), consult `read_default_instance(env, home)`. Gains an optional
  `home: Path | None = None` parameter, which `state_directory`,
  `archive_path` and `forget_ledger_file` already hold or can pass, so tests
  keep control of it (`state_directory.py:11-15`, `archive_path.py:13-17`).
- `atrium/state/state_directory.py`, `archive_path.py`, `forget_ledger_file.py`:
  pass `home` through to `instance_directory`.
- `atrium/context/context_configuration.py`: replace the duplicated resolution
  at lines 20-24 with `instance_directory()`; report the step that answered in a
  new `via` field (`environment`, `working_directory`, `default_file`,
  `legacy`). Add the status `default_file` so a client can display it.
- `atrium/context/context_response.py:24`: add `configuration_legacy_default`
  to the warnings when the status is `legacy_default` and the state directory has
  no `index.sqlite3`. A caller that reaches `~/.atrium` with nothing there is the
  failure in the backlog and today produces no warning.
- `atrium/session/resolve_pending_checkpoint.py:25-27`: the message becomes
  `no pending checkpoint '<id>' under <state directory> (instance: <path or none>)`,
  still exit 3, so the cause is readable.
- `atrium/doctor/run_doctor.py:41`: add `instance_resolution()` right after
  `entry_point_health()`.
- `README.md`: add step 4 to "Where state lives" (`README.md:348-353`), and a
  sentence after the `uv tool install` line (`README.md:50`) with the one-liner
  below; fix the hook registration examples that depend on an inline prefix to
  say the prefix is optional once the file exists.
- `plugins/atrium-codex/hooks/session-start-recall.sh:22-25`: reword the stale
  "the wrapper pins the instance" comment.

New (one exported unit per file):

- `atrium/state/default_instance_file.py`: `default_instance_file(environ, home) -> Path`.
- `atrium/state/read_default_instance.py`: `read_default_instance(environ, home) -> Path | None`
  (reads, expands, resolves, validates the config file's presence).
- `atrium/state/instance_source.py`: `instance_source(environ, cwd, home) -> str`,
  the label for `via` and the doctor.
- `atrium/doctor/instance_resolution.py`: `instance_resolution() -> Finding`.
  It calls `instance_directory({}, cwd=Path.home(), home=...)`, that is, the
  chain with an empty environment from a neutral directory, which is what a hook
  or plugin without the variable sees. Findings: `ok` when it names an instance
  (and, if the doctor itself serves an instance, the same one); `broken`
  `instance_unresolved` when it falls to `~/.atrium`, naming the exact command to
  write the file; `info` `instance_differs` (not a warning: a second instance selected on
  purpose by `SYNTOPICA_DATA` would warn forever) when it resolves a different
  instance than the one this doctor serves; `warn` `legacy_state_present` when
  `~/.atrium` holds an `index.sqlite3` while an instance exists, since some
  caller is writing there (the situation observed above).
- Tests: `tests/test_default_instance.py`, `tests/test_instance_resolution.py`.
  `tests/conftest.py` gets an autouse fixture that points `HOME` and
  `XDG_CONFIG_HOME` at a temporary directory (and removes `SYNTOPICA_DATA` and `ATRIUM_STATE`), so that no test reads the
  developer's real file (several tests call the resolvers without `home`, for
  example `tests/test_state_directory.py:22-46`).

The documented install step (the "or" half of the done-when, and what makes the
file exist on a new machine):

```
mkdir -p ~/.config/atrium && printf '%s\n' "/path/to/instance" > ~/.config/atrium/instance
```

Writing it automatically belongs in `syntopica` (`init` or `schedule` know the
data directory); that is a change in another repository and is open question 2.

### Alternatives rejected

- Keep a wrapper script that exports the variable: it is the thing `uv tool
  upgrade` replaced.
- `~/.zshenv` or the `env` block of `~/.claude/settings.json` (the current
  workaround): per client, per machine and invisible to doctor; GUI-launched
  hooks and plugins do not read the shell file.
- `launchctl setenv`: does not survive a reboot and reaches only GUI processes.
- Hard-code `~/p/wiki`: bakes the owner's layout into the engine.
- Make a missing instance a hard error instead of falling back to `~/.atrium`:
  right in the end (it would stop the stray writes), but it breaks the machine
  that deliberately has no instance (`state_directory.py:21-26`); proposed as a
  separate step (open question 3).
- Fix only the doctor and the message: detects the failure but leaves callers
  broken.

## Ordering hazard: isolate the tests first

The tests that write stray state today would, once the file exists, write to the
real instance instead of `~/.atrium`: `last-refresh` stamped by a test would hide
real staleness from the doctor, and lane telemetry would pollute the real
`lane-usage/`. So the `tests/conftest.py` fixture (HOME, XDG, `SYNTOPICA_DATA`,
`ATRIUM_STATE` all redirected, autouse) lands in the same commit as, or before,
the file reader.

## Precedence, disagreement and rollback

- One function, `instance_directory`, answers for state, archive and forget
  ledger, so the order is the same for the CLI, the MCP server, the resident
  service and `atrium context`; `context_configuration` stops repeating it. The
  Codex `instance_data()` helper stays a separate reader (it only recognises
  notes) and can name a different instance than the CLI; the doctor does not
  compare them.
- Environment variable and file disagree: the variable wins, silently, as today.
  `atrium context` reports `via: environment`; doctor reports `instance_differs`
  at info level.
- Two Macs: the file is per machine, never in a synced tree; do not place it in
  dotfiles. A file written as `~/p/wiki` is portable between Macs that share the
  layout.
- Rollback: delete the file; behaviour is then today's, and stray `~/.atrium`
  writes resume only if the tests are not isolated.

## Edge cases

- Two instances on one machine: the file names the default; `SYNTOPICA_DATA` or
  being inside the other instance wins, as today.
- A cwd inside an instance's repository now still wins over the file, so working
  in a second instance behaves as before.
- Stale file (instance moved or deleted): ignored, resolution reaches `~/.atrium`,
  and the doctor reports `instance_unresolved` with the dead path.
- A file written with `~`, trailing newline, CRLF or a BOM: strip whitespace,
  expand `~`, reject a relative result.
- Symlinked instance (the hub's `index.sqlite3` is itself a symlink into
  `~/.cache`): the instance path is resolved like `SYNTOPICA_DATA` is
  (`instance_directory.py:17`), the state symlink inside it is untouched.
- `HOME` unset or different in a sandboxed hook: `Path.home()` then points
  elsewhere and the file is not found; the result is the legacy fallback plus the
  doctor finding. `XDG_CONFIG_HOME` is deliberately not read: a shell that sets it
  and a GUI-launched hook that does not would look in two places, which is the
  caller-dependence this change removes. The only environment input to the
  file's location is `HOME`, which launchd and Claude Code both set.
- A machine with `~/.atrium` content from before instances and now a file: the
  file wins, which is the intent; the old index is not read or deleted, and
  `legacy_state_present` names it.
- Tests that never passed `home` would read the real file; handled by the
  conftest fixture. Tests that pass `home` (`tests/test_state_directory.py:54,61`)
  keep their meaning because the file lives under that home.
- The Codex `instance_data()` helper (`instance_data.py:9-24`) is a separate
  reader and is not changed; it only affects note recognition.
- Resident context service started with a different resolution than its clients:
  after the change both resolve the same step for the same file, so the socket
  matches (`serve_context.py:27`).

## Migration

- Existing installs keep working: no file means no behaviour change, and every
  environment variable keeps priority.
- Hub Mac (this one): create the file once. The wrapper can stay; once the file
  exists the wrapper is redundant. The stray `~/.atrium` here needs a decision
  before anyone deletes it (open question 4): it holds `lane-usage` and a small
  index, written as recently as today.
- Office Mac: it already has `SYNTOPICA_DATA` in `~/.zshenv` and in Claude Code's
  settings. Create the file there, then the two workarounds can be removed at the
  owner's convenience; leaving them is harmless.
- MBP: same as the hub.
- The `uv tool upgrade` case is covered because the file lives outside the tool
  environment.
- Rollback: delete the file. The code treats absence as today's behaviour, so
  rolling back the code needs no data change either; the new `via` and warning
  fields in `atrium context` JSON are additive.
- Schema impact: the `configuration` block of the context response gains `via`
  (additive); `CONTEXT_SCHEMA_VERSION` would stay unless a client treats unknown
  keys as errors (not checked; `plugins/atrium-context/hooks/instance-directory.js:3-7`
  reads only `configuration.source`).

## Acceptance checks

Original checklist from 2026-12-08. See the current results below.

1. Unit, precedence (`tests/test_default_instance.py`): with a temp home holding
   the file naming a temp instance, `state_directory({}, cwd=<non-instance git
   repo>, home=<temp home>)` equals `<instance>/atrium`; with `SYNTOPICA_DATA`
   set to another instance it equals that one's state; with `ATRIUM_STATE`
   set it equals that; inside an instance's own tree the file is ignored.
2. Unit, invalid file contents: empty, relative, nonexistent, directory
   without `syntopica.config.json` each give `<home>/.atrium`.
3. Unit, archive and ledger: `archive_path` and `forget_ledger_file` follow the
   same file (`tests/test_default_instance.py`).
4. The backlog scenario, end to end on a scratch instance: build it with
   `atrium ingest-notes`, write the file, then run with a stripped environment
   from a plain git repository: `env -i HOME=<temp home> PATH=... atrium context "<known word>" --project . --json`
   exits 0 with `configuration.via == "default_file"` and non-empty evidence;
   remove the file and expect `index_status != "ok"` plus the warning
   `configuration_legacy_default` (not run).
5. `env -i HOME=<temp home> atrium record-session --checkpoint 0123456789abcdef --nothing-durable`
   exits 3 with a message that names the state directory searched (not run).
6. Doctor: `atrium doctor` on an instance with no file prints
   `instance_unresolved` as FAIL with the one-liner; with the file prints ok;
   with `~/.atrium/index.sqlite3` present and the file set, prints
   `legacy_state_present` as a warning (not run).
7. Upgrade survival, manual on one Mac: write the file, remove the wrapper and
   `SYNTOPICA_DATA` from `~/.zshenv`, run `uv tool upgrade atrium`, start a new
   Claude Code session in a repository, confirm the prompt retrieval line is
   green and `atrium doctor` is ok (not run).
8. `uv run pytest tests/test_state_directory.py tests/test_archive_path.py -q`
   still passes (not run).

## Open questions for the owner

1. File location and name: `~/.config/atrium/instance` as proposed, or
   `~/.syntopica/instance` so that other syntopica engines (brain, clips) can
   share it? Atrium alone is the smaller change.
2. Should `syntopica init` / `syntopica schedule` write the file (cross-repo), so
   the hub sets it up and the README one-liner is only the manual path?
3. Should a writer command with no resolved instance (nothing from steps 1-4)
   refuse instead of creating `~/.atrium`? It would stop the stray writes seen
   on this Mac, at the cost of breaking a deliberately instance-less machine.
4. What may happen to the live `~/.atrium` on this Mac (index, `lane-usage`)?
   I did not identify which caller writes it, and did not touch it.
5. Should the LaunchAgents on the hub Macs also carry `SYNTOPICA_DATA`, as the
   ones `syntopica schedule` generates do? With the file they no longer need to;
   without it they depend on a wrapper.

## Verification pass (2026-12-08)

Adversarial read by a second agent. No build, test, indexer or `atrium`
subcommand was run and no application file changed. Evidence: file reads,
`readlink`, one `ps`, `ls`, and read-only `sqlite3 -readonly` counts on the stray
index.

Checked and held: the resolution chain at `state_directory.py:16-35`,
`instance_directory.py:15-18`, `find_data_directory.py:16-22`; the archive,
forget-ledger and registry fallbacks; `open_store.py:41-43` and `:52-53` (a write
open creates `~/.atrium/index.sqlite3`); `context_response.py:24-25` (no warning
for `legacy_default`); `context_configuration.py:20-24` (duplicated, no
`.resolve()`); `resolve_pending_checkpoint.py:25-27` (no state directory in the
message); `archive_path.py:30-31`; the plist findings (no `SYNTOPICA` in the
refresh, context or synthesis plists; the context one execs the wrapper at line
11); the README and hook lines 23-26/50, 104-108, 126-130, 200, 241-243, 342-357;
the stale comment at `session-start-recall.sh:22-25`.

Corrected:
- `find_pending_checkpoint.py` citations are lines 26-28, not 29-31.
- The `-shm` evidence of a live writer was dropped; the likely writer (the test
  suite, with no HOME or state isolation) was added with its evidence and marked
  as not proven.
- The wrapper is a symlink to a dotfiles script, and atrium is not a uv tool on
  this Mac, so the "upgrade would replace the wrapper" risk is not live here.
- The SessionEnd hook kicks `dev.syntopica.atrium-refresh`, which is not the
  label installed here.
- `XDG_CONFIG_HOME` support removed from the design (caller-dependent file
  location); test isolation made a precondition; `instance_differs` is info.

Not verified: that the test suite is the writer (no test was run); the Codex
hooks' environment; whether the Claude Code mod passes its full environment to
`$.process.run`; `~/.claude/hooks/atrium-refresh-on-session-end.sh`; whether
`uv tool upgrade` would overwrite a symlinked `~/.local/bin/atrium`.

## Implementation outline and tests affected

1. Set a temporary home before test collection in `tests/conftest.py`. The MCP adapter chooses its index at import. Clear inherited state, instance and index overrides. Use a fresh home per test so a default file never leaks to the next test. Preserve the existing writer isolation and server fixture.
2. Keep the existing precedence tests in `test_state_directory.py`, `test_archive_path.py` and the forget ledger tests. Add a validated file reader and a single resolver returning the instance with its origin. Pass the optional home through all three callers and use the same resolver for context metadata.
3. Exercise an ordinary Git checkout, conflicting overrides, malformed files, local config overrides, the legacy fallback and a synthetic pending checkpoint. Run the existing record-session and context tests. Document the install command and check the environment-free default in doctor. Doctor's existing severities are ok, warn and broken, so intentional differences use ok with code `instance_differs`.
4. The following test modules call `main()` without either state variable in the module source. Include all nine in isolation checks: `test_index_consistency`, `test_third_party_origin`, `test_note_ingest`, `test_noop_refresh`, `test_admission_breakdown`, `test_embed_progress`, `test_context_indexes`, `test_status_staleness` and `test_reconciliation_sweep`. Keep the old machine's index untouched. An isolated reproduction establishes the write path, not who wrote the original files.


## Local validation, 2026-12-26

`pytest -q tests/test_{default_instance,instance_resolution,instance_precedence,invalid_instance_pointer,state_isolation,state_directory,archive_path,record_session}.py` covers the default file, precedence, archive, forget ledger, diagnostic findings, a synthetic checkpoint and CLI context in another repository. The source of a valid pointer appears as `via: default_file`, preserving the existing configuration status. The doctor warns on a legacy-only machine and reports a broken default when an instance was selected but an unrelated caller would miss it. Real installations and live data were left alone. No wrapper removal, tool upgrade or cross-machine test was performed.

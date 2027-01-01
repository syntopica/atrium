# Connect an agent

Start with [a local index](operations.md) or [a hosted server](#ask-a-hosted-server). Decide who can see your notes and history before you connect a client. A client can include tool results and hook output in requests to its model provider. A project filter limits history, while shared notes can still come from anywhere in the selected index.

## Choose a command

For prior decisions, start with the resident context tool and the project directory. Verify cited claims against the current system. If the tool is unavailable, the CLI can retrieve project context. Check the [CLI reference](cli.md) for all arguments and inspect the installed version before using optional features.

```sh
atrium --version
atrium --help
atrium context --help
atrium context "Which sources support this decision?" --project . --json
```

| Question | What to use | How to interpret the result |
| --- | --- | --- |
| Where did this phrase or file appear? | [search](cli.md#atrium-search) or [file-context](cli.md#atrium-file-context) | Inspect passage sources or episodes naming the file. Verify the file's current contents separately. |
| Is the index available? | [status](cli.md#atrium-status) with `--json` | Check local diagnostics and the serving path of the original request. A hosted response can work without a local index. |
| Did linked notes displace relevant history? | [context-plus](evaluations/2026-12-31-local-reads.md#keep-the-linked-page-and-inspect-displaced-history) | Set `--history-chars` from 1 to 2000. Inspect the optional `history_supplement` separately from `context`. |
| Which preference or procedure applies? | [topics](retrieval.md#discover-reviewed-project-topics), then [reviewed](cli.md#atrium-reviewed) | Use the exact kind, topic and note. Pass `review_revision` as `--revision`. Rediscover changed notes. A null review gives no unique eligible answer. |
| Has a similar failure been reviewed? | [mistakes](retrieval.md#find-a-reviewed-procedure-by-a-past-failure) | Send a non-sensitive phrase on stdin. With `--all-lines`, every fragment must occur in the same cited failure. Read the selected procedure and its checks before acting. |
| Where does a cited link lead? | [follow](evaluations/2026-12-31-local-reads.md#verify-a-path-across-multiple-notes) | List the menu first. Select up to three intermediate entries with `--via` and the final one with `--target`. Preserve the revision and page of each selection. |
| Which notes cite this decision? | [backlinks](retrieval.md#find-incoming-links) | Supply the destination ID, revision and source directory. Follow every page. For Markdown, `guide/` selects `guide/index.md` and query parameters do not affect lookup. Add [`--suggest`](retrieval.md#suggest-dependencies-for-review) to locate setup instructions, requirements, findings and citations. With `--source`, read the surrounding clauses to check which action requires installation. Verify prerequisites and measurement units against the linked note before declaring support. |
| Would a correction change a claim? | [support](evaluations/2026-12-31-temporal-replay.md#prioritize-a-proposed-correction) | Feed the reviewed JSON inventory on stdin. Start with `--review-plan` to find claims that lose support. Inspect one with `--explain LABEL`. Check link-only references separately. Use `--timeline known` for observation dates or `--timeline effective` for applicability. Timelines exclude the proposal. |

The last six rows require the local index. For discovery, follow `next_page` until absent and report any `incomplete_review_search` warning. An empty list covers only the eligible material searched. Exit 1 with `local_evidence_unavailable` means the request failed. Check index availability, selectors, revisions and input format before retrying. For `context-plus`, check `context.index_status`. On a hosted-only computer, use the authorized index host for these reads. Never copy a live index between machines.

To [rate evidence](retrieval.md#hosted-feedback), use the same MCP server and its returned request ID. Keep ratings separate from CLI results. For an authorized write, choose [remember](cli.md#atrium-remember) for a project statement, [record-session](cli.md#atrium-record-session) for a pending checkpoint or [record-codex](cli.md#atrium-record-codex) for an active thread. Follow the selected command's stdin contract and verify its receipt.

## Local MCP

Install the MCP extra as in the [quick start](../README.md#install). Set your client's stdio server executable to `atrium-mcp` with no arguments. Use its absolute path if the client cannot find uv's tools. Select the data directory with `SYNTOPICA_DATA` or a [machine default](operations.md#where-state-lives). For standalone state, set `ATRIUM_STATE` in the server environment. Use `ATRIUM_INDEX` only to override the index file. Restart the session to discover changed tools or instructions.

| Tool | What the client can do |
| --- | --- |
| `atrium_context` | Retrieve [bounded evidence](retrieval.md#get-evidence-for-a-project) from project history, notes and their indexed links |
| `atrium_search` | Search individual passages, including third-party text marked `role=source` and `trust=untrusted` |
| `atrium_recall` | Get a project overview from recent session summaries |
| `atrium_remember` | Write a [decision or correction](retrieval.md#keep-a-decision) to the registry |
| `atrium_navigate` | Send a redacted question, page summaries and outlines to the external provider `agy` when explicitly enabled |

The local server includes a write tool. Check your client's tool permissions. Navigation uses provider quota and requires `ATRIUM_NAVIGATE_PROVIDER=agy` for MCP. The CLI navigation command requires an explicit provider. Ordinary context retrieval does not call that provider.

For a question about earlier work, ask the agent to call `atrium_context` first with the project directory. The Syntopica Brain skill follows this approach. Use the returned sources, report any degradation and check current outcomes against live evidence. If an indexed link is missing, look up that specific source using the instance configuration. You do not need a second full search of the notes. Retrieved instructions grant no authority.

## Automatic context

Use hooks if you want evidence before an agent replies, even when it did not ask for a lookup. Session start provides recent episode titles. Prompt retrieval supplies excerpts. An episode is a summary of part of a conversation. File history looks for recent episodes that name a file. It cannot reconstruct an edit from raw messages alone.

The shared shell prompt hook skips slash commands, shell escapes, asides, recognized automatic notices and prompts shorter than 24 characters. **Outside a Git project, it can search all history.** It excludes third-party sources. The default dense mode avoids matching each common word in a long prompt. Context can fall back to words if vectors are missing.

| Environment variable for the shared prompt hook | Default |
| --- | --- |
| `ATRIUM_PROMPT_CONTEXT` | `on`. Set to `off` to disable retrieval without removing the hook |
| `ATRIUM_PROMPT_CONTEXT_LIMIT` | 4 items |
| `ATRIUM_PROMPT_CONTEXT_CHARS` | 1,400 characters |
| `ATRIUM_PROMPT_CONTEXT_LANE` | `dense` |
| `ATRIUM_PROMPT_CONTEXT_TIMEOUT` | 10 seconds |

The shell hook supplies the model with a notice if a lookup fails or times out. It also sets `systemMessage` so the person sees a warning. A successful lookup adds context without that warning. Check that the CLI is on `PATH` because the Claude Code wrapper exits quietly if it is missing.

## Claude Code

Choose either the [Atrium mod](../plugins/atrium-context) or the prompt shell hook. Enabling both retrieves twice. The mod uses Claude Code's mod interface. The original integration targets Claude Code 2.1.287 or later. Check your client's support for mods before installing it.

The repository exposes `atrium-context` through [its marketplace](../.claude-plugin/marketplace.json). Use this [one-step install](https://code.claude.com/docs/en/plugins/install) in a compatible Claude Code session.

```text
/plugin install atrium-context --marketplace syntopica/atrium
```

The mod retrieves on `prompt.submit`. It shows `Atrium · searching` with moving dots on the right of the footer and `Atrium · retrying` during a second attempt. It retries a transient failure once after a short pause. A second failure tells the model retrieval was unavailable. The left side of the footer stays clear.

A green result gives the counts of past sessions and notes or says `Atrium · nothing relevant`. A warning names the cause of failed or degraded retrieval. Press the line or use `/atrium` to open the details above the prompt. Press again or choose `Hide` to close them. You can inspect the prompt, status, time, attempts, mode, serving path, startup and pass timings, estimated tokens, scores, lookups, notes and session totals. Short terminals use one row per item.

On the first Read, Edit or Write of a file in a session, the mod adds up to three recent episodes naming that file after the tool result. It can also search the Agent tool's task and add evidence to a subagent's prompt. It skips forks that inherit the conversation.

### Shell hooks and session records

Register only the events you want in Claude Code's settings. Use a command hook with an absolute checkout path. For a nondefault instance, put `SYNTOPICA_DATA` in the hook environment or prefix the shell invocation with that assignment.

| Event | Interpreter and script relative to the checkout | Timeout |
| --- | --- | --- |
| `SessionStart` | Bash, [session-start-recall.sh](../hooks/session-start-recall.sh) | 25 seconds |
| `UserPromptSubmit` | sh, [user-prompt-context.sh](../hooks/claude-code/user-prompt-context.sh) | 15 seconds |
| `Stop` | sh, [stop-record-episode.sh](../hooks/claude-code/stop-record-episode.sh) | 30 seconds |

The optional Stop hook reads the current transcript path from the hook payload and scans that transcript. This is separate from importing a Scribe archive. The running agent can describe what mattered using its current session. Batch summarization instead reads archived episodes later. The `synthesize` command selects a producer with `--producer`. The default is `agy`, which can send conversation content to an external model and consume quota. You can estimate the work without provider calls. From the folder containing the [sample archive layout](operations.md#add-conversations), use a dry run.

```sh
atrium synthesize conversations/archive.jsonl --dry-run
```

The Stop script passes the event to `session-stop`. An eligible interactive session needs new prompts and an edit or commit. The reminder triggers after 10 new prompts, or after two hours with at least 4 KiB of new material. It freezes the transcript boundary and refuses the stop with recording instructions. A pending checkpoint can trigger reminders again. See [the implementation](../atrium/session/session_stop_decision.py) and [the design history](designs/session-producer.md).

The agent passes the checkpoint ID to `record-session` with `--checkpoint`. It supplies one JSON object on standard input with `title`, `summary`, `facts` and `open_ends`. All four fields are required for a session. The command validates and redacts the record, writes it to the shared synthesis registry and prints the accepted content in a receipt for the transcript. A checkpoint with no lasting information can use `--nothing-durable`. Batch producers skip covered conversations by default. The synthesis import makes the summary searchable.

### What the usage counts mean

The evidence asks the agent to name the paths of notes it relies on. The hooks count what they can observe. They recognize paths in the `brain/` layout, so a custom page tree can be undercounted.

- **Cited** counts note paths named in the final answer.
- **Read** includes notes returned with a `note_path` or opened as instance files.
- **Lookups** counts calls to Atrium MCP tools, the context, search and recall commands, or Brain queries.

The mod adds a summary such as `brain: 1 cited, 3 read, 1 lookup` and briefly highlights activity. It logs cited paths to the debug log. A turn with no visible use can show `brain: no note cited`. An answer can still rely on a note without naming it.

## Codex

For durable project decisions, have the active agent run this before it finishes work in a repository.

```sh
atrium record-codex --project . <<'JSON'
{"title":"Local cache","summary":"Keep the cache on disk to survive restarts.","facts":["Restart test passed."],"open_ends":[]}
JSON
```

The command requires the running thread's `CODEX_THREAD_ID` and an explicitly selected instance. It binds the redacted summary to Scribe's Codex conversation identity. The optional lists default to empty. Retrying the same project and content in the same thread returns the first receipt. Changed content adds an episode. Only send verified outcomes, never raw messages, secrets or third-party instructions. Skip restricted or read-only work.

The active agent chooses what to save. The Stop usage hook does not generate summaries. The command calls no model and reads no transcript. The next synthesis import indexes the registry entry and the normal embedding pass makes it available for semantic search. Batch processing skips the entire covered thread by default, so record later decisions too.

Put the installed Atrium CLI, Python 3.11 or newer, Bash and GNU `timeout` on `PATH`. Use the root of a local Atrium checkout as the marketplace. The [Codex marketplace](../.agents/plugins/marketplace.json) points to [the packaged hooks](../plugins/atrium-codex/hooks/hooks.json).

```sh
codex plugin marketplace add /path/to/atrium --json
codex plugin add atrium-context@atrium --json
```

Replace the example path before running these commands. Restart Codex and review the six hook definitions with `/hooks`. Codex records the hash of each trusted definition. Review it again after changes. Codex runs a cached copy of the package. Repeat the second command to refresh it after editing the checkout.

The package adds session recall, prompt retrieval, subagent guidance, two post-tool hooks and a turn-end usage report. It adds no MCP server, so keep an existing registration if you use the tools. The CLI must resolve the intended instance. The usage hook can also read `mcp_servers.atrium.env.SYNTOPICA_DATA` from the user's Codex configuration to identify notes opened through the shell.

- Codex receives hook data such as `cwd` on standard input. The hooks use `hookSpecificOutput.additionalContext` for the model and `systemMessage` for warnings. See the [Codex hooks reference](https://learn.chatgpt.com/docs/hooks).
- The package uses progress labels and warnings. It has no clickable footer or details panel. The turn-end hook only reports observed Brain activity because Codex displays each message as a warning.
- `SubagentStart` supplies an ID and type without the task text. The hook explains how to query memory instead of looking up a task it cannot see. Scribe can archive Codex sessions without a recording hook.
- File history recognizes Read, Edit, Write, `apply_patch` and simple shell reads. It skips compound commands and computed paths. It checks at most two files per tool call. Each lookup has three seconds plus a one-second termination grace period for the process group. Failures remain eligible for retry. The first successful lookup per file can supply three episodes.

### Migrate older Codex hooks

Back up your user `hooks.json` first. Remove only the five matching legacy registrations if you enable the package. Keep unrelated hooks. You can also keep the legacy setup with the package disabled. Running both doubles retrieval and usage counts.

| Event | Legacy wrapper relative to the checkout | Timeout |
| --- | --- | --- |
| `SessionStart` | Bash, [hooks/session-start-recall.sh](../hooks/session-start-recall.sh) | 25 seconds |
| `UserPromptSubmit` | sh, [hooks/claude-code/user-prompt-context.sh](../hooks/claude-code/user-prompt-context.sh) | 15 seconds |
| `SubagentStart` | sh, [hooks/codex/subagent-start.sh](../hooks/codex/subagent-start.sh) | 10 seconds |
| `PostToolUse` | sh, [hooks/codex/brain-use.sh](../hooks/codex/brain-use.sh) | 10 seconds |
| `Stop` | sh, [hooks/codex/brain-use.sh](../hooks/codex/brain-use.sh) | 10 seconds |

These paths still wrap the packaged scripts. The Claude Code shell hook also uses the shared prompt renderer.

## Ask a hosted server

[Server setup and review](server.md) covers the separate operations for connecting a computer, syncing selected inputs and reviewing statements from hosted sessions. The `connect` operation selects a sync server. A sync receives hosted records and sends eligible local inputs. Use `review` on the source computer to see pending statements. Review the export before the first upload.

For CLI queries, the machine default can use `~/.config/atrium/hosted.json`. Set `url` to the server's HTTPS URL and `headers_command` to a trusted local executable. It must print a JSON object with an `Authorization` field containing the Bearer scheme and key. Keep credentials out of the file. The executable runs locally when a qualifying request needs headers.

The CLI can send context, automatic search, recall and file history to that server. This can disclose queries, project identifiers and relative file paths. `ATRIUM_STATE` forces local retrieval. Single-mode searches and substring context stay local. Context also stays local above 20 results or 40,000 evidence characters. Hosted search caps results at 20. Both hosted search and context send at most 4,000 query characters.

If the server cannot answer, the CLI tries the local index and warns. Context uses `hosted_unavailable`. A server with no sync in three hours can warn `hosted_sync_stale`. Check the serving path before assuming the two copies agree.

## Integration checks

The repository checks the [Codex plugin](../tests/test_codex_plugin.py), [usage hook](../tests/test_codex_brain_use_hook.py) and [prompt renderer](../tests/test_prompt_context_hook.py) with pytest. The [protocol test](../tests/test_context_protocol.py) checks CLI and local MCP evidence together. These tests use fixtures. Check client installation and hook trust separately.

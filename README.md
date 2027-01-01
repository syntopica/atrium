<p align="center"><img src="https://raw.githubusercontent.com/syntopica/atrium/main/docs/images/hero.png" width="100%" alt="Atrium: your coding agents remember past sessions. A robot with a magnifying glass picks one past decision out of scattered chats and links it to its source"></p>

# Atrium

**Search your coding agent's chat history and Markdown notes locally with the CLI or an MCP server.**

[![Quality](https://github.com/syntopica/atrium/actions/workflows/quality.yml/badge.svg?branch=main)](https://github.com/syntopica/atrium/actions/workflows/quality.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](https://github.com/syntopica/atrium/blob/main/LICENSE)
[![Python 3.11 to 3.14](https://img.shields.io/badge/python-3.11--3.14-blue)](https://github.com/syntopica/atrium/blob/main/pyproject.toml)

Your agent wants to retry a checkout request after a timeout. Last week you spent an afternoon finding out why that can charge a customer twice. Now the agent is investigating it all over again.

Atrium builds a local SQLite index of the conversations you export and the notes you choose. Search once to find the original decision and the instructions you wrote afterwards. Each result points back to its source.

<p align="center"><img src="https://raw.githubusercontent.com/syntopica/atrium/main/docs/images/how-it-works.png" width="100%" alt="How it works: ask, search, cite, answer"></p>

## Install

You need Python 3.11 to 3.14 with SQLite FTS5 and its trigram tokenizer. Install uv first. Use Python 3.13 for this example. ONNX Runtime has no package for Python 3.15 yet. [Download the source](https://github.com/syntopica/atrium/archive/refs/heads/main.zip), unpack it and open a terminal in the folder containing `pyproject.toml`.

```sh
uv tool install --python 3.13 '.[mcp]'
```

This installs `atrium` and the dependencies for `atrium-mcp`, the Model Context Protocol server. Make sure uv's tool executable directory is on your `PATH`. You can omit `[mcp]` if you only want the CLI.

## Find a past decision

Run this block from the same folder. It uses [a fictional chat and one note](https://github.com/syntopica/atrium/tree/main/docs/example). The block creates a fresh index. The parentheses keep the setting local to the example. Word search needs no model, account or running server.

```sh
(
  set -e
  ATRIUM_STATE=$(mktemp -d "${TMPDIR:-/tmp}/atrium.XXXXXXXX")
  export ATRIUM_STATE
  atrium ingest docs/example/chat.jsonl
  atrium ingest-notes docs/example/notes
  atrium search checkout --words
)
```

After the import counts and temporary path, you should see both matches.

```text
  [1] codex 2026-03-10  score=0.325 lane=words
      Then leave automatic retries off for checkout. A retry charged the card twice.
      source: ac5d32da48ff conversation: 45b89a5d14e3

  [2] brain   score=0.305 lane=words
      After a checkout timeout, look up the order by its payment ID before you retry.
      source: 4df2c71a9581 conversation: payments.md
```

`codex` identifies the chat in the sample. `brain` is the default label for Markdown files, even if you have never installed Brain. The `source` field shows the first 12 characters of the revision hash.

To try your own material, start with [a folder of notes or a Scribe export](https://github.com/syntopica/atrium/blob/main/docs/operations.md). A full import can remove missing entries from the index. Keep the demo separate from your own data.

## What you get

- **Find a name or a fragment.** Search for `WAL` as a word without matching `wall`, or switch to substring search when you only remember part of a name.
- **Search by meaning.** Build local embeddings for notes and session summaries. You can combine word and semantic results or ask for either one alone.
- **Give an agent the sources.** The `atrium_context` tool returns excerpts, revision hashes, dates and warnings. Limit conversation history to one Git repository and still find notes shared across projects.
- **Follow a decision.** Context can follow a link from one indexed note to another. You set the maximum number of results and how much text reaches the agent.
- **Check who cites a note.** Before changing a decision, use [backlinks](https://github.com/syntopica/atrium/blob/main/docs/retrieval.md#find-incoming-links) to list references in a local directory and inspect a selected source.
- **Find claims to review.** [Backlink suggestions](https://github.com/syntopica/atrium/blob/main/docs/retrieval.md#suggest-dependencies-for-review) flag English and Spanish setup instructions, requirements, dependencies, attributed findings and citations to evidence or measurement tables. Local Markdown links resolve even with query parameters. A link to `guide/` selects `guide/index.md`. See the [installation replay](https://github.com/syntopica/atrium/blob/main/docs/evaluations/2026-12-31-local-reads.md#installation-replay) for linked prerequisites. For instructions like “Before running the demo, complete the setup,” read the introduction to see which demo needs it. See the [bilingual evaluation](https://github.com/syntopica/atrium/blob/main/docs/evaluations/2026-12-31-local-reads.md#full-lesson-replay).
- **Prioritize a correction.** Run [support --review-plan](https://github.com/syntopica/atrium/blob/main/docs/evaluations/2026-12-31-temporal-replay.md#prioritize-a-proposed-correction) on a reviewed inventory to separate claims that lose support from those with another source and notes that merely link to the decision.
- **Keep a correction.** Save a decision with `atrium_remember`. Mark the older session summary it replaces so later sessions can still find the history and see the correction.

## Status and limits

Atrium is an early release (0.1.0). CI runs on Ubuntu with Python 3.11 and 3.13. The example also ran on macOS. The CLI uses Unix file locks and does not run on native Windows.

Atrium does not collect your chat history on installation or watch your notes for changes. Import again after edits or set up a refresh. If you only need to find text in a few files, use your editor's folder search. For a complete conversation, open the export. Atrium skips tool output and short replies such as "OK".

Raw chat messages support text search only. Semantic search needs a model download and runs on the CPU. A recent import cannot tell you whether an old decision still applies. Check the current code before you act on it.

## Privacy and safety

The example reads only the supplied chat and notes as inputs. It writes the index, a refresh timestamp and a log of which search mode you used. It sends no questions or records over the network. The temporary folder remains after the block ends.

### Where state lives

`ATRIUM_STATE` selects a state directory. Otherwise Atrium looks for a [configured instance](https://github.com/syntopica/atrium/blob/main/docs/operations.md#where-state-lives) and falls back to `~/.atrium`. Keep this directory private. The index contains text. Context logs include questions after redaction, and the registry can hold the only copy of a saved decision.

Use a folder of reviewed files. The notes importer refuses a Git repository it cannot query, for example when Git is not installed. Redaction can miss secrets. Keep third-party text separate and mark it with `--third-party` so it stays out of automatic context. Treat retrieved text as evidence, never as permission to run a command.

Atrium downloads missing models from Hugging Face. An agent can send excerpts to its provider. Optional remote summarization, navigation and [server sync](https://github.com/syntopica/atrium/blob/main/docs/server.md) can send content off your machine. Review [what each integration reads and sends](https://github.com/syntopica/atrium/blob/main/docs/agents.md) before enabling it.

## Where Atrium fits in Syntopica

Atrium works alone with Markdown files or an existing compatible export. [Scribe](https://github.com/syntopica/scribe) collects and redacts conversations for import. If you keep your notes in [Brain](https://github.com/syntopica/brain), Atrium can read the page folders in its configuration.

## Documentation

| Guide | What you can do |
| --- | --- |
| [Import and refresh](https://github.com/syntopica/atrium/blob/main/docs/operations.md) | Choose a data directory, index notes and chats, manage backups and apply erasures |
| [CLI reference](https://github.com/syntopica/atrium/blob/main/docs/cli.md) | Find every command, nested action, argument and stdin contract |
| [Search and context](https://github.com/syntopica/atrium/blob/main/docs/retrieval.md) | Choose a search mode, check sources, read JSON results and save decisions |
| [Connect an agent](https://github.com/syntopica/atrium/blob/main/docs/agents.md) | Set up local MCP or hooks for Claude Code and Codex |
| [Monitor an index](https://github.com/syntopica/atrium/blob/main/docs/monitoring.md) | Diagnose stale results, missing records and failed jobs |
| [Run a memory server](https://github.com/syntopica/atrium/blob/main/docs/server.md) | Review what you share, set access limits and recover a server |

## Contributing

Read the [Syntopica contribution guide](https://github.com/syntopica/.github/blob/main/CONTRIBUTING.md) and the [local development notes](https://github.com/syntopica/atrium/blob/main/docs/retrieval.md#development). [Report bugs](https://github.com/syntopica/atrium/issues) with a small fictional example. For a security issue, use the [private advisory form](https://github.com/syntopica/atrium/security/advisories/new).

## License

[MIT](https://github.com/syntopica/atrium/blob/main/LICENSE)

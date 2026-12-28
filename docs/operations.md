# Import and refresh your data

[Install Atrium](../README.md#install) first. Use a private directory outside the source checkout. Keep your original notes and exports. Atrium can rebuild the SQLite index from its inputs.

## Start with your own notes

Put the Markdown files you want to search in a folder called `pages`. Start in its parent directory with no existing `state` folder. Use the same terminal for the examples below.

```sh
export ATRIUM_STATE="$PWD/state"
atrium ingest-notes pages --exclude sources
atrium search onboarding --words
```

Replace `onboarding` with a word in your notes. A notes-only setup works without conversation capture. The import updates `last-refresh`, so the refresh check can pass even while `doctor` reports `archive_missing`. The timestamp alone says nothing about your chat history.

The importer reads `*.md`, skips hidden paths, symbolic links to files and `node_modules`, and splits long notes into sections. Repeat `--exclude` to skip a directory name at any depth. When Git can list the tree, Atrium skips ignored, untracked files. If the folder belongs to a repository and Git cannot list it, the import is refused. Put only files you want indexed in the folder.

A full import removes entries missing from that provider's input. Check the directory before you run it. An empty or misspelled path can clear a provider's indexed notes. Use `--partial` for a subset. Use distinct provider names and distinct relative paths across trees. Two providers cannot own the same relative file name.

Keep saved articles and other people's text in a separate folder. This example uses a folder called `third-party` next to `pages`.

```sh
atrium ingest-notes third-party --provider clippings --third-party
```

This marks the text as `source`. Explicit word and substring searches can return it with a warning. Atrium excludes it from embeddings and automatic context. The directory name alone does not set that mark.

## Add conversations

[Scribe](https://github.com/syntopica/scribe) collects conversations, redacts them and verifies the archive. Exporting copies transcript content. Review the sources, destination and redaction before using real chats. Give Atrium the resulting JSONL file, never a provider's live storage directory.

In a hub checkout, Scribe lives under `engines/scribe`. Its `conversations:export` package script accepts `--source claude-code` to select Claude Code and `--output` for the export path. Use a new file for a one-off export. Merge a slice into the archive through Scribe before using it as a full replacement.

These commands index a full export at `conversations/archive.jsonl` and search it for the word `checkout`.

```sh
atrium ingest conversations/archive.jsonl
atrium search checkout --words
```

Atrium indexes user and assistant messages. It skips tool calls and their results, bare acknowledgements and some automated prompts. It checks declared counts and rejects duplicate conversation IDs. It relies on Scribe for the content hash check. For health checks, select the instance that owns the archive or pass the archive path to `doctor` with `--archive`. Importing a path once does not make it the default.

A complete export with a declared count can remove absent conversations from the index. Use `--partial` for a slice. For a segment delivery, exit 5 means you need a full ingest first. This can happen when the generation, workspace aliases or forget ledger changed.

## Where state lives

Atrium resolves state once per CLI invocation. The first matching choice wins.

1. `ATRIUM_STATE` names the state directory itself. Use it for a standalone index or a second index on purpose.
2. `SYNTOPICA_DATA` names a Syntopica data directory. Atrium uses its `atrium.path`, which defaults to `atrium/`.
3. Starting at the working directory, Atrium looks for the nearest `syntopica.config.json`. It stops at another Git repository boundary.
4. The machine default is the directory named in `~/.config/atrium/instance`. Put one absolute path there, optionally starting with `~/`. The target must contain `syntopica.config.json`.
5. Without an instance, including a missing or invalid pointer, Atrium uses `~/.atrium`.

To change the default, create the parent folder if needed and replace the pointer's contents with the data directory path. Keep this file local. Check `doctor` from an unrelated repository without either environment variable. A default helps shell commands, hooks and MCP find the same data after an upgrade. Restart long-running clients after changes.

`syntopica.local.json` overrides `syntopica.config.json`. Relative section paths resolve against the file that declares them. The instance archive defaults to `conversations/archive.jsonl` under the data directory. `ATRIUM_STATE` changes state independently of archive discovery. The CLI's global `--index` option and MCP's `ATRIUM_INDEX` change only the index file.

Keep state out of version control. Rebuild `index.sqlite3` on each machine instead of syncing a live database. Sync the source archive separately. One earlier system needed five rebuilds in 27 days after syncing a mutable index. Atrium derives stable record IDs from source identifiers. Project mapping can still depend on local worktrees and aliases.

Preserve the synthesis registry, saved statements, workspace aliases and decision files when you rebuild. Deleting the entire state directory can lose information that exists nowhere else.

## Check recovery without the original indexes

Run the [recovery drill](../tests/test_memory_recovery.py) from a checkout with the server and test dependencies installed.

```sh
uv run --no-sync pytest -q tests/test_memory_recovery.py tests/test_hosted_durability.py tests/test_server_rebuild.py
```

The drill uses invented data, a loopback server and temporary directories. It records file sizes and SHA-256 digests before copying the inputs, removes the original directories and rebuilds both indexes. It compares records, revisions, workspace mapping, supersessions, review outcomes and delivery progress. Three hosted statements have reached the source. A fourth must still be waiting on the server. Separate tests interrupt the receipt before it reaches the server and after the server records it but before the reply arrives.

The drill checks every inventoried file by leaving it out once. It also removes a single withdrawal while keeping the earlier acceptance. SQLite can still return the expected rows until the next import, when the withdrawn statement becomes visible again. A mismatch names the affected file without printing its contents. A separate sync from the recovered source to an empty server verifies that the pending statement cannot return from that source alone.

For an actual recovery, keep the restored copy offline until you have checked it against an independent inventory from the same backup.

- Preserve the verified archive generation, original page trees and their trust settings, every synthesis record including saved statements and unserved variants, the active recipe and workspace aliases. Include the forget and review ledgers, erasure marks and sync holdbacks. Resolve the configured paths on the source machine. Some files can live outside the state directory.
- Preserve the private server backup separately, including its registry, pages, decisions, identity, hosted order and receipts. Check the source cursor against the matching server and the actual records received. A receipt alone cannot recover a statement. If the server is lost before delivery, the only copy may be lost with it.
- Stop on missing or changed inputs, a pending erasure, a damaged record, a changed decision or an unexplained delivery gap. Reconcile against current deletion decisions before serving or syncing an older backup. Never restore erased content to fill a gap.

The drill verifies the synthetic copies only. It does not validate live backups, credentials, capture, or model availability. Follow the [server recovery procedure](server.md) for a restored or replacement server. A new server needs fresh keys and a source-first sync.

## Use configured Brain pages

For a managed layout, create a [Syntopica](https://github.com/syntopica/syntopica) instance with the Brain and Atrium components. The Atrium component supplies a checkout. Install the CLI separately if you want it on your path. Work from the data directory. The hub layout places the checkout at `engines/atrium`. If you have one notes folder called `pages`, you can run the checkout directly instead of installing the CLI globally. Choose the interpreter explicitly because uv can pick a different Python when you run it from a parent directory.

```sh
uv run --python 3.13 --no-default-groups --project engines/atrium atrium ingest-notes pages --exclude sources
uv run --python 3.13 --no-default-groups --project engines/atrium atrium search onboarding --words
```

For several page roots, use configured ingestion instead of that single-folder import. First preview the proposed changes with the installed CLI.

```sh
atrium ingest-pages --list
```

The preview lists groups, missing directories and paths a sweep would remove. It neither pulls nor writes pages. Inspect it before migrating. The same note can have a different identifier after migration.

- `brain.pages` lists directories relative to the instance. Local arrays replace tracked arrays. Files under `brain.sources` stay out of curated retrieval.
- The deepest matching repository in `brain.shared` owns a page directory. Give mounts distinct folder names. Each gets the provider `brain-<folder name>`. Other pages use `brain`.
- Note identifiers include the path from the instance root in both the index and sync exports. Use that root as the corresponding sync page folder.
- A missing directory preserves the group's current index. Removing more than 10% of one provider's pages requires `--allow-shrink` after review. Scheduled refresh never uses that override.

Use `ingest-pages` without `--list` to index the available trees. With `--pull` it first tries to fast-forward shared repositories. A refused pull alone prints a warning and can still exit 0 using local content. A skipped group can fail the pass.

The command records pull failures in `<state>/pull-refusals.json`, keyed by provider. Reasons include `repository busy`, `detached HEAD or no upstream`, `fetch failed`, `fast-forward refused`, `timeout` and `unavailable repository`. Status and doctor warn until a later pull succeeds or the provider leaves the configuration and a pull updates the file. Previews and runs without `--pull` leave it alone.

## Schedule a refresh and keep backups separate

Review [the refresh script](../bin/atrium-refresh) before scheduling it. It requires `SYNTOPICA_DATA`, the checkout's `.venv/bin/atrium` and Scribe under `engines/scribe` or `SCRIBE_CHECKOUT`. It reads the archive and state paths from the instance configuration, the same way the CLI does.

The job exports every client Scribe supports unless the instance names some. To choose, list them in `.config/refresh-sources` under the data directory, separated by commas, spaces or new lines, for example `claude-code,codex`. Lines starting with `#` are comments. A file that names no client fails the pass without exporting. The list limits new exports only, so conversations already in the archive stay there.

The job exports a slice through Scribe and imports it into the full archive. It indexes that archive, indexes session summaries, refreshes configured pages with `--pull` and embeds missing vectors. It can read real transcripts through Scribe and contact Git remotes and model hosts. See [monitoring](monitoring.md) for partial failures.

An import can copy gigabytes to `archive.jsonl.backup-<stamp>` beside the archive before replacing it. The default script keeps the newest backup there. To avoid a synced folder, set `ATRIUM_ARCHIVE_BACKUP_DIR` to an absolute directory in the refresh job's environment. This applies to the launchd job installed by the hub's `schedule` command or your own scheduler. Scribe creates the directory if needed and prunes older matching backups there. Protect backups like the archive itself.

## Apply an erasure

Use Scribe to erase the source first. Give Atrium's `erase` command the applied plan with `--plan`. Review the report before adding `--apply`. Atrium checks that the configured archive generation descends from the plan's target or matches it. It requires the instance's own index.

An interrupted operation can stay pending. An unreadable registry file or a write-ahead log that cannot be truncated leaves it pending with exit 4. Resolve the file or reader problem and repeat with `--apply`. Omitting the plan resumes pending work. Search, recall, context and sync refuse an unfinished index. Context reports `erasure_unfinished`. If you restore an older index, run a full archive ingest followed by `ingest-synthesis` before relying on it.

## Review repeated tool notices in segment mode

A summary can describe an automatic tool notice instead of work you want to remember. After a successful refresh with no deliveries pending, use Scribe's `export-materialized` operation with the same `--root` and `--state` as the refresh job. Set `--output` to a fresh full JSONL export in a private temporary directory outside the synced tree. Reserve room for the entire archive.

Use Atrium's `forget` operation with `--echoes` and pass that file to `--materialized`. Inspect the report before adding `--apply`. Atrium checks the generation, refresh inventory, index, record count and payload digest, then rechecks the generation after scanning. A missing export or failed check stops the operation before it writes the ledger. Segment mode never falls back to the frozen archive.

Further capture can change content without changing the generation ID or count. Repeat the refresh and export after a capture. Remove the temporary export after review. The next ingest applies the ledger.

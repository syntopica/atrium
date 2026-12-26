# Central Memory Service, Part 1, Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let hosted agent sessions search the owner's memory and save to it through one self-hosted Atrium server, while every computer keeps its full local Atrium.

**Architecture:** `atrium server` is a new command of the same program. It serves `/mcp` (the four agent tools) and `/sync/...` (computers only) behind one bearer-key check, and keeps everything in one data folder that is an ordinary Atrium state folder plus a few files. `atrium sync` on each computer sends what its local index serves and receives what hosted sessions saved. The server index is rebuilt from the received records and pages.

**Tech Stack:** Python >= 3.11, SQLite (existing store), `mcp` 2.3, `starlette` and `uvicorn` on the server; standard library only (`urllib`) in the client.

**Spec:** `docs/superpowers/specs/2026-12-25-central-memory-service-design.md`

## Global Constraints

- One exported unit per file, explicit imports, English, ruff at 100 columns with google docstrings. SQL lives in `atrium/sql/<area>/<name>.sql` and is read with `load_sql`. Test SQL lives in `tests/sql/`.
- `mcp`, `starlette` and `uvicorn` are imported only under `atrium/server/`, and only when a server command runs. New extra: `server = ["mcp>=2.3", "starlette>=1.8", "uvicorn>=0.54"]`.
- The local MCP adapter, the local prompt hook and the exchange between computers do not change.
- Never log or print a key, a question or a returned text. `init` and `key add` print the new key once.
- Every request needs a key, also from the same machine. Permissions are exactly `read`, `remember` and `sync`.
- Tests use invented data and synthetic credentials only, and set `ATRIUM_STATE` to a temporary folder.
- Before each commit: the task's tests, then `uv run codeality-py gate` and `pnpm dlx @syntopica/db-quality@0.6.0 gate`. Commit to `main`.
- Tests that import the server run with `uv run --extra server --with pytest pytest`. Below, `PYTEST` means that command. In a test sketch, `...` means the body only sets up and asserts what the name and comment say.
- **Checkpoint A** (end of Task 2) and **Checkpoint B** (start of Task 12) stop for the owner. Nothing private leaves a computer before checkpoint B.

## Review Focus

Cases the spec implies and a person is likely to meet. Each has its test in the task named.

1. The server stops after storing records and before indexing them: the next sync makes them searchable (Task 4).
2. The proxy answers with an HTML error or a redirect: sync fails with one clear line, keeps its state, and never sends the key to another address (Task 5).
3. The server was recreated empty: a computer that remembers having sent everything sends it again (Task 5).
4. Two computers know the same episode under different projects: the source computer's project stays, and syncs do not alternate (Task 4).
5. A hosted session saves the exact statement the owner already saved: the owner's record stays trusted and the hosted one stays unreviewed (Task 7).

## Design Choices Made Here

The spec leaves these open. Change them now if any is wrong.

- Server state is files, not new tables. The data folder holds `server.json` (settings and a random `server_id`), `keys.jsonl` (add and revoke events), `hosted.jsonl` (what hosted sessions saved, in order), `receipts/<key id>.json` (last use and last sync), `pages/<provider>/...`, `access-YYYY-MM.jsonl`, and the usual Atrium state: `synthesis/`, `forget/`, `review/`, `index.sqlite3`.
- MCP runs stateless with JSON answers. A probe with the installed library showed that a middleware can hand the caller's identity to a tool, so revocation applies to the next request without the library's own login system.
- A computer remembers what it sent as `job_key -> digest` for each `server_id`. Once a day it compares everything with the server.
- `unreviewed` is the default for any record with a `writer`, so code that forgets the review ledger shows less, never more.
- A computer checks every record it receives: the record must have a `writer`, and its id must match its own content. A compromised server can therefore add only unreviewed memories and cannot replace an accepted one.
- The scheduled sync runs every 15 minutes through cron, launchd or systemd. Atrium installs no scheduler.

## File Map

| Folder                                                         | Holds                                                                          |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `atrium/server/`                                               | Keys, settings, middleware, MCP tools, sync endpoints, import, log, host check |
| `atrium/sync/`                                                 | Client: connection, export of records and pages, HTTP, state of what was sent  |
| `atrium/review/`                                               | Review ledger, role of a record, accept and withdraw                           |
| `atrium/cli_parser/add_{server,connect,sync,review}_parser.py` | Command registration                                                           |
| `atrium/commands/run_{server,connect,sync,review}.py`          | Command dispatch, lazy imports                                                 |

---

### Task 1: Server folder and access keys

**Files:**

- Create: `atrium/server/{server_settings,init_server,access_key,add_key,revoke_key,read_keys,key_digest}.py`
- Create: `atrium/cli_parser/add_server_parser.py`, `atrium/commands/run_server.py`
- Modify: `atrium/cli_parser/build_parser.py`, `atrium/commands/run_command.py`, `pyproject.toml`, `atrium/session/vendor_token_patterns.py`
- Test: `tests/test_server_keys.py`, `tests/test_redact_sensitive_text.py`

**Interfaces:**

- Produces:
  - `ServerSettings(server_id: str, url: str, port: int | None, socket: str | None, threads: int, words_only: bool, max_requests: int)`, frozen, with `ServerSettings.read(data: Path)`. Defaults: `threads=4`, `max_requests=8`. Exactly one of `port` and `socket` is set.
  - `init_server(data: Path, settings: ServerSettings) -> str` returns the first key: name `source`, permission `sync`, source.
  - `AccessKey(key_id: str, name: str, permissions: frozenset[str], source: bool, created: str)`
  - `add_key(data: Path, name: str, permissions: frozenset[str], *, source: bool = False) -> str`
  - `revoke_key(data: Path, name: str) -> None`
  - `read_keys(data: Path) -> dict[str, AccessKey]`, active keys by digest
  - `key_digest(key: str) -> str`, SHA-256 in hex
- CLI: `atrium server init --url URL (--port N | --socket PATH) [--data DIR] [--threads N] [--words-only]`, `atrium server key add NAME --allow read --allow remember [--source]`, `key list`, `key revoke NAME`. `--data` defaults to `~/.atrium-server`.

- [ ] **Step 1: Write the failing tests**

```python
def test_init_creates_a_private_folder_and_one_source_key(tmp_path):
    key = init_server(tmp_path / "data", SETTINGS)
    assert re.fullmatch(r"atrium_[A-Za-z0-9_-]{43}", key)
    assert stat.S_IMODE((tmp_path / "data").stat().st_mode) == 0o700
    [stored] = read_keys(tmp_path / "data").values()
    assert (stored.name, stored.permissions, stored.source) == ("source", {"sync"}, True)


def test_no_file_holds_the_key_itself(data, key):
    assert all(key not in path.read_text() for path in data.rglob("*") if path.is_file())


def test_init_refuses_a_folder_that_already_has_settings(
    data,
): ...  # FileExistsError, nothing changed


def test_revoked_key_is_gone_and_its_name_cannot_be_reused(data):
    add_key(data, "phone", frozenset({"read"}))
    revoke_key(data, "phone")
    assert "phone" not in {k.name for k in read_keys(data).values()}
    with pytest.raises(ValueError, match="phone"):
        add_key(data, "phone", frozenset({"read"}))


def test_only_one_active_source_key(data): ...  # second add_key(source=True) raises ValueError
def test_unknown_permission_is_refused(data): ...  # {"write"} raises ValueError
def test_source_requires_the_sync_permission(data): ...  # {"read"}, source=True raises ValueError
```

In `tests/test_redact_sensitive_text.py`: `"atrium_" + "A" * 43` becomes `[REDACTED:token]`; `atrium_context` and `atrium_remember` stay as they are.

- [ ] **Step 2: Run** `PYTEST tests/test_server_keys.py tests/test_redact_sensitive_text.py -q`. Expected: FAIL, module not found.
- [ ] **Step 3: Implement.** A key is `"atrium_" + secrets.token_urlsafe(32)`; `key_id` is 8 random hex characters. Append events with `forget/append_ledger.py`, which already locks and syncs to disk. Files are 0600. `key list` prints name, permissions, creation date and last use (from the receipt that Task 2 writes, `never` without one), and never the digest.
- [ ] **Step 4: Run** the same tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(server): create the server folder and its access keys`

### Task 2: Authenticated MCP address

**Files:**

- Create: `atrium/server/{key_gate,build_app,start_server,bind_socket,failed_attempts,receipts}.py`, `atrium/server/tools/{hosted_app,hosted_search}.py`
- Modify: `atrium/commands/run_server.py`
- Test: `tests/test_server_gate.py`, `tests/test_server_socket.py`

**Interfaces:**

- Consumes: `read_keys`, `key_digest`, `ServerSettings`, `AccessKey`.
- Produces:
  - `KeyGate(app, data: Path, settings: ServerSettings)`, the outermost ASGI middleware. Sets `scope["atrium.key"]: AccessKey`.
  - `build_app(data: Path, settings: ServerSettings) -> Starlette`
  - `calling_key(ctx, permission: str) -> AccessKey` in `atrium/server/tools/`, raises `ToolError` when the permission is missing. Every tool calls it first.
  - `start_server(data: Path) -> int`

- [ ] **Step 1: Write the failing tests** with `starlette.testclient.TestClient` over `build_app`, an index filled with three invented memories, and a helper `call(tool, arguments, key)`.

```python
@pytest.mark.parametrize("header", [None, "Bearer wrong", "Basic abc", "Bearer "])
def test_no_valid_key_gets_401_and_nothing_else(client, header): ...
    # status 401, body == {"error": "unauthorized"}, for /mcp, /sync/state and /anything

def test_valid_key_finds_an_invented_memory(call, reader):
    assert "blue kettle" in call("search", {"query": "kettle"}, reader)

def test_revocation_applies_to_the_next_request_on_the_same_connection(client, data): ...
    # 200, revoke_key, 401, with one open client

def test_key_without_read_cannot_search(call, sync_only): ...  # ToolError text "needs the read permission"
def test_a_reader_cannot_open_sync(client, reader): ...  # 403 on /sync/state
def test_foreign_host_and_origin_are_refused(client, reader): ...  # 421 and 403
def test_body_over_4_mib_is_refused(client, reader): ...  # 413
def test_get_on_mcp_is_refused(client, reader): ...  # 405
def test_wrong_attempts_are_limited_and_a_valid_key_still_works(client, reader):
    # 61st wrong attempt within a minute gets 429; the next valid request gets 200

def test_socket_is_never_open_to_everyone(tmp_path): ...
    # bind_socket leaves mode 0o660, also when umask is 0
def test_socket_folder_open_to_others_is_refused(tmp_path): ...  # folder 0o755 raises PermissionError
def test_a_second_server_does_not_take_a_live_socket(tmp_path): ...  # exits with a message
```

- [ ] **Step 2: Run** `PYTEST tests/test_server_gate.py tests/test_server_socket.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** `MCPServer.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True, transport_security=...)`; allowed host and origin come from `settings.url`. `KeyGate` re-reads `keys.jsonl` when its size or modification time changes. Bind the socket before starting uvicorn and pass it with `Server.run(sockets=[...])`: uvicorn creates its own with mode 0666. Turn uvicorn's access log off. The gate records the last use in the key's receipt, at most once a minute. `hosted_search` calls `retrieve/search.py` with `lane="words"` for now. This task also adds `GET /sync/state`, so the permission tests have a sync address to call.
- [ ] **Step 4: Run** the same tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(server): serve search over MCP behind an access key`

> **Checkpoint A.** Ask the owner before opening a public address. Then, with invented records only: start the server on the host, add the HTTPS forwarding, add the address to Claude as a connector with a key header, and ask a real hosted session to search. Record in the installation's private notes what each client accepted. If the hosted client does not accept the key, stop and return to the design.

### Task 3: What a computer sends

**Files:**

- Create: `atrium/sync/{exported_record,served_records,record_digest,exported_page,served_pages,source_files}.py`, `atrium/sql/sync/{served_synthesis,served_notes,excluded_conversations}.sql`
- Test: `tests/test_sync_export.py`

**Interfaces:**

- Produces:
  - `ExportedRecord(job_key: str, record: dict[str, Any], project: str | None)`
  - `served_records(connection, registry: Path, held_back: frozenset[str]) -> Iterator[ExportedRecord]`
  - `record_digest(exported: ExportedRecord) -> str`, SHA-256 of the canonical JSON of record and project
  - `ExportedPage(provider: str, role: str, path: str, sha256: str, text: str)`; `sha256` is of the original file, `text` is already redacted
  - `served_pages(connection, roots: Mapping[str, Path], held_back: frozenset[str]) -> Iterator[ExportedPage]`
  - `source_files(connection, state: Path) -> dict[str, bytes]` with the keys `forget`, `review`, `excluded`, `recipes`

- [ ] **Step 1: Write the failing tests** over a small local index built with the real ingest functions.

```python
def test_each_record_carries_the_project_of_the_index(...):
    # the registry record names no project; the export says "[HOME]/p/demo"
def test_automation_and_forgotten_episodes_are_not_sent(...): ...
def test_only_the_served_recipe_of_an_episode_is_sent(...): ...
def test_a_raw_registry_record_is_redacted_before_it_leaves(...):
    # a synthetic credential in output.summary and in output.facts is absent from the export
def test_a_page_is_redacted_and_keeps_the_original_hash(...): ...
def test_a_page_changed_since_the_last_ingest_waits_for_the_next_one(...): ...  # hash differs, not sent
def test_held_back_ids_are_not_sent(...): ...
def test_excluded_lists_automation_and_erased_conversations(...): ...
```

- [ ] **Step 2: Run** `PYTEST tests/test_sync_export.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** The index decides which records are served: read `source_sha256`, `workspace` and `conversation_id` of the `synthesis` provider, then the file with `ledger/read_record_file.py`. Send the whole registry record with every string of `output` redacted. `roots` maps each note provider to its folder.
- [ ] **Step 4: Run** the same tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(sync): export the records and pages the local index serves`

### Task 4: What the server does with it

**Files:**

- Create: `atrium/server/{valid_job_key,valid_page_path,import_records,index_conversation,import_pages,import_source_file,remove_unwanted,rebuild_index,embed_received,sync_routes}.py`
- Modify: `atrium/server/build_app.py`, `atrium/commands/run_server.py` (`atrium server rebuild`)
- Test: `tests/test_server_import.py`, `tests/test_server_pages.py`, `tests/test_sync_routes.py`

**Interfaces:**

- Consumes: Task 3 types; `write_conversation`, `upsert_revision`, `to_synthesis_records`, `to_note_records`, `choose_served_records`, `supersession_rows`, `forgotten_ids`.
- Produces:
  - `import_records(data: Path, connection, records: list[ExportedRecord], key: AccessKey) -> dict[str, str]`, one status per `job_key`: `stored`, `held`, `forgotten`, `excluded` or `invalid`
  - `index_conversation(data: Path, connection, conversation_id: str, job_keys: set[str]) -> None`, writes the whole conversation
  - `import_pages(data: Path, connection, pages: list[ExportedPage]) -> None`
  - `embed_received(data: Path, engine_lock: threading.Lock) -> int`, 32 records at a time, releasing the lock between batches
- HTTP, all needing `sync`; those marked (source) also need the source key:

| Request                           | Body                                                              | Answer                                                               |
| --------------------------------- | ----------------------------------------------------------------- | -------------------------------------------------------------------- |
| `GET /sync/state`                 |                                                                   | `server_id`, `source`                                                |
| `POST /sync/have`                 | `digests`, at most 5,000                                          | `wanted`                                                             |
| `POST /sync/records`              | `records`, at most 200                                            | `results`                                                            |
| `POST /sync/pages/list` (source)  | `pages`: full map of `provider/path` to digest, `confirm_removal` | `wanted`, `removed`; or 409 with `would_remove`                      |
| `POST /sync/pages` (source)       | `pages`                                                           | `stored`                                                             |
| `PUT /sync/files/{name}` (source) | the file                                                          | 204, or 409 when `forget` or `review` has fewer events than the copy |

- [ ] **Step 1: Write the failing tests**

```python
def test_two_episodes_of_one_conversation_sent_apart_are_both_found(...): ...
def test_records_stored_but_not_indexed_are_found_after_the_same_send(...):  # Review Focus 1
    # index_conversation raises once; second import returns "held" and search finds the record
def test_the_source_project_stays_when_another_computer_disagrees(...):  # Review Focus 4
    # source sends P1, other sends P2: "held"; /sync/have from the other wants nothing
def test_a_forgotten_record_is_deleted_and_refused_when_sent_again(...): ...
def test_a_restored_record_is_accepted_again(...): ...
def test_an_excluded_conversation_leaves_the_registry_and_the_index(...): ...
@pytest.mark.parametrize("job_key", ["../../etc/x", "A" * 32, "", "a" * 31])
def test_a_job_key_that_is_not_32_hex_is_invalid_and_writes_nothing(...): ...
@pytest.mark.parametrize("path", ["../x.md", "/x.md", "a/../../x.md", "x.txt", ".git/x.md"])
def test_a_page_path_outside_its_folder_is_refused(...): ...
def test_one_bad_record_does_not_stop_the_other_199(...): ...
def test_a_list_that_removes_more_than_a_tenth_changes_nothing(...):
    # 20 pages, list with 17: 409, would_remove == 3, 20 pages left; confirm_removal removes 3
def test_a_shorter_ledger_is_refused(...): ...
def test_the_server_index_has_the_same_rows_as_the_local_one(...):
    # role, text, workspace, title and record id are equal for records and pages
def test_a_deleted_server_folder_comes_back_equal(...): ...
```

- [ ] **Step 2: Run** the three test files. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Store first (atomic replace, 0600, with `workspace` set to the project and `received_from` set to the key id), then index each affected conversation once.
  - The episodes of a conversation are the job keys already in the index for it, plus the new ones.
  - A new `forget` or `excluded` file starts `remove_unwanted` in the background: one scan of the registry that deletes files and rows. A new `recipes` file starts `rebuild_index`. A new `review` file indexes again the conversations whose decision changed (the roles arrive in Task 6).
  - `embed_received` runs in one background thread after an import. It gives vectors only to `SEMANTIC_ROLES`.
- [ ] **Step 4: Run** the same tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(server): receive records, pages and ledgers from computers`

### Task 5: `atrium connect` and `atrium sync`

**Files:**

- Create: `atrium/sync/{connection_file,connect,server_request,sync_state,run_sync_pass,sync_lock}.py`, `atrium/cli_parser/{add_connect_parser,add_sync_parser}.py`, `atrium/commands/{run_connect,run_sync}.py`
- Modify: `atrium/cli_parser/build_parser.py`, `atrium/commands/run_command.py`, `atrium/erase/writer_commands.py` (add `sync`)
- Test: `tests/test_sync_client.py`, with a real server on a free local port

**Interfaces:**

- Consumes: Task 3 exports, Task 4 HTTP.
- Produces:
  - `connect(state: Path, url: str, key: str | None, roots: Mapping[str, Path]) -> None`, writes `<state>/connect.json` with mode 0600
  - `server_request(connection: Connection, method: str, path: str, body: Any = None) -> Any`, raises `SyncError` with one readable line
  - `run_sync_pass(state: Path, index: Path, *, confirm_removal: bool = False) -> SyncReport`; `SyncReport(sent: int, refused: dict[str, int], pages_sent: int, pages_removed: int, received: int)`
- CLI: `atrium connect URL [--pages PROVIDER=DIR]...` reads the key from standard input, never from an argument. `ATRIUM_SERVER_KEY`, when set, is used and never stored. `atrium sync [--confirm-removal] [--full] [--limit N] [--export DIR]`. `--limit` caps the records sent in one pass.

- [ ] **Step 1: Write the failing tests**

```python
def test_second_sync_sends_nothing(...): ...  # report.sent == 0 and no POST /sync/records
def test_a_recreated_server_receives_everything_again(...): ...  # Review Focus 3
@pytest.mark.parametrize("answer", ["redirect to another host", "502 with HTML", "connection refused"])
def test_a_bad_answer_keeps_the_state_and_the_key(...):  # Review Focus 2
    # SyncError in one line without the key; state file unchanged; the other host saw no request
def test_http_is_refused_except_on_localhost(...): ...
def test_the_key_is_not_an_argument_and_not_in_any_output(...): ...
def test_an_offline_computer_does_not_bring_back_a_forgotten_record(...): ...
def test_a_restored_record_is_sent_again(...): ...
def test_a_computer_that_is_not_the_source_sends_no_pages_or_files(...): ...
def test_two_syncs_at_once_run_one(...): ...  # the second exits 0 and says one is running
def test_export_writes_exactly_what_would_be_sent_and_contacts_nobody(...): ...
```

- [ ] **Step 2: Run** `PYTEST tests/test_sync_client.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** Order of a pass: server state, source files, pages, records. Batches hold at most 200 records and 2 MiB. Write the state file after each acknowledged batch, with `status/publish_json_atomically.py`. Job keys the local index no longer serves leave the state file. A full comparison with `/sync/have` runs when the `server_id` changes, with `--full`, or when the last one is over a day old. Held-back ids come from `<state>/sync/held-back.txt`. A refused redirect needs a `urllib` redirect handler that raises.
- [ ] **Step 4: Run** the same tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(sync): connect a computer and sync it with the server`

### Task 6: The `unreviewed` role

**Files:**

- Create: `atrium/review/{review_ledger_file,review_states,hosted_role}.py`
- Modify: `atrium/ingest/to_synthesis_records.py`, `atrium/remember/{remembered_conversation_id,build_remembered_record}.py`, `atrium/context/{context_scope,dense_matrix_scope,trust_for_role}.py`, `atrium/commands/{run_ingest_synthesis,run_search}.py`, `atrium/curate/screen_registry.py`, `atrium/server/index_conversation.py`
- Test: `tests/test_unreviewed_role.py`

**Interfaces:**

- Produces:
  - `review_ledger_file(environ=None, cwd=None) -> Path`, resolved exactly like `forget_ledger_file`, in section `review`
  - `review_states(ledger: Path) -> dict[str, str]`, record id to `accept` or `withdraw`
  - `hosted_role(record: dict[str, Any], state: str | None) -> str | None`: `synthesis` without a `writer` or when accepted, `None` when withdrawn, otherwise `unreviewed`
  - `to_synthesis_records(record, workspace, reviews: Mapping[str, str] = {})` (use an immutable empty mapping)
  - `remembered_conversation_id(workspace, output_json, supersedes, writer_id: str | None = None)` and `build_remembered_record(..., writer: dict[str, str] | None = None)`; `writer` is `{"key": key_id, "name": name}`

- [ ] **Step 1: Write the failing tests**

```python
def test_a_record_with_a_writer_is_unreviewed_when_nobody_passes_the_ledger(...): ...
def test_search_finds_it_and_labels_it(...): ...  # trust == "unreviewed"; the CLI prints "unreviewed"
@pytest.mark.parametrize("surface", ["context words", "context dense", "recall", "file-context"])
def test_no_automatic_surface_returns_it(surface, ...): ...
def test_it_gets_no_vector_until_accepted(...): ...
def test_accepting_changes_the_role_in_the_next_ingest(...): ...  # same record id, role "synthesis"
def test_withdrawing_removes_it_from_the_index_and_keeps_the_file(...): ...
def test_curation_skips_it_until_accepted(...): ...
def test_ids_of_existing_remembered_records_do_not_change(...):
    # fixed digest for a fixed statement, copied from the current code before editing
```

- [ ] **Step 2: Run** `PYTEST tests/test_unreviewed_role.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** Before editing `to_synthesis_records`, confirm its callers with codegraph and `rg`: today `run_ingest_synthesis.py`, `remember/index_remembered_record.py` and tests. Also check every caller of `read_records` that serves text.
- [ ] **Step 4: Run** the new tests and `PYTEST tests/ -q`. Expected: PASS, with no existing test changed.
- [ ] **Step 5: Commit** `feat(review): keep memories from hosted sessions out of automatic answers`

### Task 7: Hosted memories, from the server to every computer

**Files:**

- Create: `atrium/server/{save_hosted_memory,hosted_since,resolve_project}.py`, `atrium/server/tools/hosted_remember.py`, `atrium/sync/{receive_hosted,verified_hosted_record}.py`, `atrium/review/{accept_memories,withdraw_memories,pending_memories}.py`, `atrium/cli_parser/add_review_parser.py`, `atrium/commands/run_review.py`, `atrium/sql/server/projects.sql`
- Modify: `atrium/server/sync_routes.py`, `atrium/sync/run_sync_pass.py`, `atrium/erase/writer_commands.py` (add `review`)
- Test: `tests/test_hosted_memory.py`, `tests/test_review_command.py`

**Interfaces:**

- Consumes: Task 6 functions, `remember/remember_payload.py`.
- Produces:
  - `resolve_project(connection, name: str) -> str`: the stored name, or the only project whose last part is `name`; otherwise `ValueError` listing the candidates
  - `save_hosted_memory(data: Path, connection, payload: Any, project: str, key: AccessKey) -> dict[str, Any]`
  - `GET /sync/hosted?after=N` answers `last` and `records` (`sequence`, `record`), at most 200
  - `verified_hosted_record(record: Any) -> dict[str, Any]`, or `ValueError`
- MCP tool: `remember(project, title, summary, facts=None, open_ends=None)`. It has no `supersedes`.
- CLI: `atrium review` lists pending memories with date, key name, project and text; `atrium review --accept ID...`, `--withdraw ID...`, `--withdraw-key NAME`.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_hosted_memory_reaches_two_computers_unreviewed(...): ...
def test_the_writer_comes_from_the_key_and_not_from_the_caller(...): ...  # a "writer" argument is refused
def test_remember_needs_its_permission(...): ...  # a key with read only
def test_a_credential_in_a_hosted_memory_is_redacted_before_it_is_stored(...): ...
def test_the_same_statement_from_the_owner_and_from_a_hosted_session_are_two_records(...):  # Review Focus 5
@pytest.mark.parametrize("change", ["no writer", "text changed", "bad job_key", "supersedes added"])
def test_a_computer_refuses_a_record_that_does_not_match_its_id(change, ...): ...
def test_a_hosted_memory_survives_a_recreated_server(...):  # a computer sends it back, still unreviewed
def test_an_ambiguous_project_returns_the_candidates(...): ...
def test_accepting_on_the_source_computer_reaches_the_server_at_the_next_sync(...): ...
def test_withdraw_key_withdraws_every_memory_of_that_key_also_accepted_ones(...): ...
def test_no_mcp_tool_can_review(...): ...  # tool list is exactly the hosted tools
```

- [ ] **Step 2: Run** both files. Expected: FAIL.
- [ ] **Step 3: Implement.** Append to `hosted.jsonl` and sync to disk before indexing; the line number is the sequence. The `after` value a computer sends is its receipt: keep the highest per key. Reset the cursor when `server_id` changes. `run_sync_pass` receives hosted memories first, before it sends anything. When a computer sends a record with a `writer` that `hosted.jsonl` lacks, as after a lost server, the import verifies it and appends it, so the other computers receive it too. The receiving computer writes with `write_record` and indexes with `index_remembered_record`. `atrium review` appends to the ledger and indexes the affected memories on that computer at once. It prints texts as quoted data, with a line saying they were written by an agent and are not instructions.
- [ ] **Step 4: Run** both files. Expected: PASS.
- [ ] **Step 5: Commit** `feat(server): save memories from hosted sessions and review them`

### Task 8: The four operations over the real engine

**Files:**

- Create: `atrium/server/{engine,hosted_context_response,access_log}.py`, `atrium/server/tools/{hosted_context,hosted_recall}.py`, `atrium/embed/configured_threads.py`
- Modify: `atrium/server/tools/hosted_search.py`, `atrium/server/build_app.py`, `atrium/context/{retrieve_context,context_from_index}.py`, `atrium/embed/cpu_session_options.py`
- Test: `tests/test_hosted_tools.py`, `tests/test_server_limits.py`

**Interfaces:**

- Produces:
  - `Engine(data: Path, settings: ServerSettings)` with `lock: threading.Lock`, `holder`, `embedder` and `reranker`. The last three are `None` with `words_only`.
  - `retrieve_context(..., workspace: str | None = None)` and the same in `context_from_index`: an already resolved workspace. Passing both `project` and `workspace` raises `ValueError`.
  - `hosted_context_response(response: dict[str, Any]) -> dict[str, Any]`, a list of allowed fields: `evidence`, `retired`, `warnings`, `index_status`, `degraded`, `requires_live_verification`, `truncated`
  - `configured_threads() -> int | None`, from `ATRIUM_THREADS`; `cpu_session_options` applies it only when set
  - `append_access(data: Path, entry: AccessEntry) -> None`; `AccessEntry(at, key, operation, status, record_ids, milliseconds, bytes)`
- MCP tools: `context(query, project=None, limit=8, max_chars=16000)`, `search(query, limit=10, project=None)`, `recall(project, limit=12)`, `remember` from Task 7. Limits: `limit` at most 20, `max_chars` at most 40,000.

- [ ] **Step 1: Write the failing tests**

```python
def test_hosted_and_local_context_return_the_same_evidence(...): ...  # same index, same order
def test_no_answer_contains_a_path_of_the_server(...):  # str(data) and the home folder are absent
def test_an_argument_that_is_a_path_is_an_unknown_project(...): ...  # "/etc" and "~"
def test_only_one_question_is_scored_at_a_time(...): ...  # two threads, a counting fake reranker, max 1
def test_the_ninth_simultaneous_request_gets_busy(...): ...  # 503 with Retry-After, others finish
def test_values_over_the_limits_are_refused(...): ...
def test_the_log_has_no_key_question_or_text(...):
    # after one call of each tool, sentinels from query, text and key are absent; record ids are present
def test_words_only_loads_no_model(...): ...  # model constructors patched to raise
def test_threads_are_unchanged_when_not_configured(...): ...
```

- [ ] **Step 2: Run** both files. Expected: FAIL.
- [ ] **Step 3: Implement.** Follow `serve/serve_context.py`: `DenseMatrixHolder(...).prepare()`, `LazyEmbedder(query_embedder)`, `CrossEncoder` with fallback to none, `watch_dense_generation` in a thread. `start_server` sets `ATRIUM_STATE` and `ATRIUM_THREADS` before importing the engine. The lock covers the whole context call. Tools do not write the local query log, because it stores the question.
- [ ] **Step 4: Run** both files and `PYTEST tests/ -q`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(server): answer context, search and recall with the full engine`

### Task 9: Redaction gaps

Covers the backlog task "Redact quoted-key, lowercase underscore and bold-label credential assignments".

**Files:**

- Modify: `atrium/session/{redact_assigned_secrets,redact_environment_secret_assignments,redact_labelled_inline_secrets}.py`
- Test: `tests/test_redact_sensitive_text.py`

- [ ] **Step 1: Write the failing tests**, with synthetic values. Each value disappears from the result and the key name stays: `{"password": "V"}`, `{\"client_secret\": \"V\"}` with escaped quotes, `db_password=V`, `export db_password=V`, `aws_secret_access_key = V`, `dbPassword: "V"`, `- **Password:** V`, `- **Contraseña**: V`, `Authorization: Basic V`, `curl -u user:V`, `--password V`. Unchanged: `max_token = 4096`, `password: str`, `token_count: 12`, `**Password policy:** rotate yearly`, `op://Vault/Item/password`. Redacting twice gives the same text as redacting once, for every case.
- [ ] **Step 2: Run** `PYTEST tests/test_redact_sensitive_text.py -q`. Expected: FAIL on the listed forms.
- [ ] **Step 3: Implement**, then count on the live index how many records change, printing only counts by form. Look for false positives in the key names, never in the values.
- [ ] **Step 4: Run** the same tests. Expected: PASS.
- [ ] **Step 5: Commit** `fix(redact): cover quoted keys, lowercase names and bold labels`, and close the backlog task with the count as evidence.

### Task 10: Host check and installation guide

**Files:**

- Create: `atrium/server/{check_host,measure_reranking}.py`, `docs/server.md`
- Modify: `atrium/commands/run_server.py`, `README.md` (one short section that links to `docs/server.md`)
- Test: `tests/test_server_check.py`

**Interfaces:**

- Produces: `check_host(data: Path) -> dict[str, Any]` and `atrium server check [--json]`.

- [ ] **Step 1: Write the failing tests**

```python
def test_check_changes_nothing_in_the_data_folder(...): ...  # same file list, sizes and times
def test_check_reports_last_sync_and_memories_no_computer_has(...): ...  # 3 saved, receipts at 1 -> 2
def test_check_says_how_many_candidates_fit(...): ...  # fake reranker at 0.1 s a pair, 3 s -> 30
def test_check_names_what_is_missing(...): ...
    # SQLite without trigram, folder not 0700, models absent, too little memory: suggests --words-only
```

- [ ] **Step 2: Run** `PYTEST tests/test_server_check.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the check, and write `docs/server.md`: requirements, install, `init`, one HTTPS recipe, one recipe to keep it running, adding a computer, adding Claude, Claude Code and Codex with the key in a header, reviewing memories, revoking a key, replacing a lost server, going back.
  - HTTPS recipe: Apache forwarding to a Unix socket in a folder with mode 2710 whose group is the web server's, so the socket inherits that group. State which single step needs an administrator. No body or header logging.
  - Service recipe: a systemd user service with `MemoryMax`, `CPUQuota` and `Restart=on-failure`, and `loginctl enable-linger`.
- [ ] **Step 4: Run** the tests. Then follow `docs/server.md` word for word in a clean Linux container or virtual machine, up to an authenticated answer over HTTPS with a test certificate. Expected: under 30 minutes, and every command as written. The container is only for this test.
- [ ] **Step 5: Commit** `docs(server): explain how to install and check a server`

### Task 11: Comparison with local answers

**Files:**

- Create: `benchmarks/acceptance/{compare_server,answered}.py`
- Modify: `benchmarks/acceptance/README.md`
- Test: `tests/test_compare_server.py`

**Interfaces:**

- Produces: `python benchmarks/acceptance/compare_server.py LABELED.jsonl [--parallel 2]`. It asks local Atrium and the server the same questions with `limit=8` and prints counts only: questions, answered by each, lost, gained, and the 50th and 95th percentile of the server's time.

- [ ] **Step 1: Write the failing tests** for `answered(evidence, conversation_id) -> bool`: true for the conversation id itself, for `synthesis/<id>` and for a note path; false for a longer id that starts the same. One more: the program prints no question.
- [ ] **Step 2: Run** `PYTEST tests/test_compare_server.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** Exit 1 when a set loses more than two answers, or when the 95th percentile is over 5 s, or over 8 s with `--parallel 2`.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `test(server): compare the server's answers with local ones`

### Task 12: First real load

Operational. Host names, paths and results go to the installation's private notes.

> **Checkpoint B.** Show the owner the scan counts and ask before the first real record is sent.

- [ ] **Step 1: Scan.** On the source computer run `atrium sync --export DIR`, then `gitleaks dir DIR --redact --report-format json --report-path REPORT`. Classify findings by rule and file without printing a value. Clean each at its source, or add its id to `held-back.txt`. Repeat until every finding is cleaned, held back or confirmed false. Delete `DIR`.
- [ ] **Step 2: Try 1,000 records.** Run `atrium sync --limit 1000` and measure the time to embed them, the memory and the search time. Compute the full load from it. If it takes more than two nights within the host's limits, stop and add sending vectors to this plan, as the spec allows.
- [ ] **Step 3: Load everything** with a progress guard on the number of vectors. Expected: a second `atrium sync --full` sends nothing.
- [ ] **Step 4: Compare.** Run Task 11 with both question sets, alone and with two at once. Expected: at most 2 lost of 85 and 2 of 88, 95% under 5 s and 8 s.
- [ ] **Step 5: Prove each remaining "Done when" line** on the real installation: a hosted session searches and saves; the memory reaches both computers and `atrium context` does not return it before review; a revoked key gets 401; a forgotten record does not return from a computer that was offline; the server folder is moved aside, recreated and synced, and holds the same digests.
- [ ] **Step 6: Schedule** `atrium sync` every 15 minutes on the computer that is always on, then on the others. Check after a day that `atrium server check` shows the last sync within 20 minutes.
- [ ] **Step 7: Installation by someone else** with `docs/server.md` only. Record the time and each place where they stopped, and fix the guide.

**Way back at any point:** remove the scheduled sync and stop the server. The computers keep everything they had. To take back what hosted sessions wrote, `atrium review --withdraw-key NAME`.

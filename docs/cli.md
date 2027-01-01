# Atrium CLI reference

Check the installed release with `atrium --version` and `atrium --help`. Append `--help` to any command path, including `atrium server key add --help`, to inspect its inputs without running the operation. Put global options before the command. Brackets in the usage lines mark optional arguments. A vertical bar separates alternatives.

| Goal | Start here |
| --- | --- |
| Find evidence or trace a file | [context](#atrium-context), [search](#atrium-search), [recall](#atrium-recall), [file-context](#atrium-file-context) |
| Read reviewed evidence locally | [topics](#atrium-topics), [mistakes](#atrium-mistakes), [reviewed](#atrium-reviewed), [follow](#atrium-follow), [backlinks](#atrium-backlinks), [support](#atrium-support), [context-plus](#atrium-context-plus) |
| Save a decision or session checkpoint | [remember](#atrium-remember), [record-session](#atrium-record-session), [record-codex](#atrium-record-codex) |
| Check freshness, failures or unanswered queries | [status](#atrium-status), [doctor](#atrium-doctor), [gaps](#atrium-gaps) |
| Build and maintain a local index | [ingest](#atrium-ingest), [ingest-pages](#atrium-ingest-pages), [embed](#atrium-embed), [operations](operations.md) |
| Inspect summaries and claims | [synthesis](#atrium-synthesis), [curate-evidence](#atrium-curate-evidence), [retrieval](retrieval.md) |
| Operate a hosted instance | [server](#atrium-server), [connect](#atrium-connect), [sync](#atrium-sync), [review](#atrium-review), [server guide](server.md) |

Read [the agent guide](agents.md#choose-a-command) before interpreting empty results. Local review commands require an indexed collection. Hosted access alone cannot run them. The [quick start](../README.md#install) builds a small example from fictional data.

Use help for discovery. Running an operation can change data, print key material, transfer records or call a model. Check the command's scope and authorization first. For example, `synthesis` reads previous results and `synthesize` can submit new work. Only use preview options listed for the selected command.

Maintainers generate the sections below with `uv run python tests/cli_reference.py` from the repository root. Replace the text below the marker with its output and run `uv run --extra server pytest -q tests/test_cli_reference.py`.

<!-- generated help -->

## atrium

```text
usage: atrium [-h] [--version] [--index INDEX]
              {ingest,ingest-notes,ingest-pages,embed,synthesize,ingest-synthesis,curate-screen,curate-evidence,curate-extract,curate-reproject,curate-cluster,curate-neighbours,curate-publishable,curate-propose,session-stop,record-session,record-codex,remember,doctor,parity,rekey-synthesis,erase,forget,repair-index,compact,search,context-plus,mistakes,reviewed,follow,backlinks,support,topics,navigate,prepare-context,context,serve-context,recall,file-context,gaps,status,synthesis,server,review,connect,sync} ...

positional arguments:
  {ingest,ingest-notes,ingest-pages,embed,synthesize,ingest-synthesis,curate-screen,curate-evidence,curate-extract,curate-reproject,curate-cluster,curate-neighbours,curate-publishable,curate-propose,session-stop,record-session,record-codex,remember,doctor,parity,rekey-synthesis,erase,forget,repair-index,compact,search,context-plus,mistakes,reviewed,follow,backlinks,support,topics,navigate,prepare-context,context,serve-context,recall,file-context,gaps,status,synthesis,server,review,connect,sync}
    ingest              Index a canonical archive
    ingest-notes        Index a tree of curated markdown notes
    ingest-pages        Index the instance's brain.pages trees
    embed               Embed semantic-layer records that lack a vector
    synthesize          Synthesize archive episodes into the registry (agy by default)
    ingest-synthesis    Index every synthesis record in the registry
    curate-screen       Screen the synthesis registry into a deterministic claim candidate
                        ledger
    curate-evidence     Check one screened claim against its indexed sources and latest
                        correction
    curate-extract      Structure a stratified sample of the claim candidate ledger with the
                        local model
    curate-reproject    Refresh claim project names from the index without a model
    curate-cluster      Adjudicate the near pairs of the claim ledger into clusters and
                        contradictions
    curate-neighbours   Embed the whole candidate ledger and count its near-duplicate pairs
    curate-publishable  Classify each claim as durable knowledge, incident evidence or session
                        mechanics
    curate-propose      Place each durable claim on a curated page and write proposals for
                        review
    session-stop        Claude Code Stop hook decision: refuse the stop when the session owes
                        a record
    record-session      Write the running session's own synthesis for a frozen checkpoint
    record-codex        Save a decision from the active Codex thread for the next synthesis
                        import
    remember            Keep one statement in a project's memory, searchable at once
    doctor              Check whether the memory would answer from a world that still exists
    parity              Compare an index rebuilt from a materialized export with --index,
                        read-only
    rekey-synthesis     Re-key the synthesis registry onto the schema 2 event id rule
    erase               Remove what was derived from the conversations an applied scribe
                        erasure plan erased
    forget              Keep records describing retired things as current out of the index, or
                        restore them
    repair-index        Check the full-text indexes against the records; rebuild an
                        inconsistent one
    compact             Rebuild both full-text lanes and VACUUM, reclaiming deleted rows'
                        space
    search              Search the index
    context-plus        Retrieve local context and separately show one scored conversation
                        displaced by links
    mistakes            Find reviewed project procedures by a failure phrase from stdin
    reviewed            Read a reviewed project topic locally
    follow              List local note links or verify a revision-pinned path
    backlinks           Find local note chunks linking to a pinned note
    support             Check dated passage support and correction impact from reviewed JSON
                        on stdin
    topics              List reviewed project topics without excerpts
    navigate            Rank curated notes using an external model
    prepare-context     Add derived context lookup indexes
    context             Retrieve bounded project and curated context
    serve-context       Keep the embedder and the vectors resident and answer `context` over a
                        socket
    recall              Render this project's session-start recall block
    file-context        Print, as JSON, this project's newest episodes that name one file
    gaps                Report, from the query log, what was asked and not answered, and what
                        was served
    status              Show what the index holds, and how stale
    synthesis           Read what synthesis did: newest records, tokens, passes
    server              Run the self-hosted memory server
    review              List, accept or withdraw the memories hosted sessions saved
    connect             Remember a memory server; the key is read from standard input, or
                        taken from ATRIUM_SERVER_KEY and not stored
    sync                Send this computer's memory to its server

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
  --index INDEX         SQLite index for local operations. Place before the command

Start with atrium context for project evidence. Run atrium COMMAND --help for inputs or atrium
server key --help for nested actions. See docs/cli.md for the full reference and
docs/agents.md for workflows.
```

## atrium ingest

```text
usage: atrium ingest [-h] [--partial] archive

Index a canonical archive

positional arguments:
  archive     Canonical conversation archive path

options:
  -h, --help  show this help message and exit
  --partial   The archive is a slice, not a source's full export: skip the sweep that removes
              conversations absent from it. Exit 5 means the slice needs a full ingest first
```

## atrium ingest-notes

```text
usage: atrium ingest-notes [-h] [--provider PROVIDER] [--exclude DIR] [--partial]
                           [--third-party]
                           root

Index a tree of curated markdown notes

positional arguments:
  root                 Root directory of Markdown notes

options:
  -h, --help           show this help message and exit
  --provider PROVIDER  Source label for this tree (default: brain)
  --exclude DIR        Directory name to skip anywhere under the root (repeatable)
  --partial            The root is a slice of the provider's notes: skip the sweep that
                       removes notes absent from it
  --third-party        The tree is saved third-party content, not the user's own words:
                       records are marked role 'source', stay lexically searchable, and are
                       never embedded or injected at session start
```

## atrium ingest-pages

```text
usage: atrium ingest-pages [-h] [--list] [--pull] [--allow-shrink]

Index the instance's brain.pages trees

options:
  -h, --help      show this help message and exit
  --list          Preview groups and removals without pulling or writing
  --pull          Try a fast-forward of each shared repository first
  --allow-shrink  Allow a provider to lose more than a tenth of its pages
```

## atrium embed

```text
usage: atrium embed [-h]

Embed semantic-layer records that lack a vector

options:
  -h, --help  show this help message and exit
```

## atrium synthesize

```text
usage: atrium synthesize [-h] [--limit LIMIT] [--dry-run]
                         [--producer {agy,claude,codex,local,max,task}] [--workers WORKERS]
                         [--model MODEL] [--effort {low,medium,high,xhigh}] [--project DIR |
                         --workspace PREFIX] [--include-session-covered]
                         archive

Synthesize archive episodes into the registry (agy by default)

positional arguments:
  archive               Canonical conversation archive path

options:
  -h, --help            show this help message and exit
  --limit LIMIT         Maximum conversations to process
  --dry-run             Preview the workload without synthesizing conversations
  --producer {agy,claude,codex,local,max,task}
                        agy: Gemini bulk quota via the Antigravity CLI (default -- the
                        standing routing rule for whole-corpus passes); claude: the Claude
                        Code CLI under the CLAUDE_CONFIG_DIR account, Haiku unless --model
                        pins one; codex: the Codex CLI's quota; local: a model served by
                        Ollama on this machine, off every quota; max: the Claude Max OAuth
                        lane; task: agy through the worker's atrium.tasks queue, --model names
                        the worker profile
  --workers WORKERS     Concurrent workers (default: 3)
  --model MODEL         Claude, Codex, agy and local lanes: pin the model instead of the lane
                        default. It enters the job key, so a different model is a different
                        population
  --effort {low,medium,high,xhigh}
                        Codex lane only: reasoning effort. Synthesis is extraction, not
                        judgement, so the account default is usually the wrong price
  --project DIR         Synthesize only the project containing DIR. Whole-corpus coverage
                        costs about a dozen weekly quota cycles; the projects actually missing
                        memory are a handful, and `status --coverage` names them
  --workspace PREFIX    Same, by stored workspace (e.g. '[HOME]/p/project-before'). The one
                        that works for a project no longer on disk -- which is precisely the
                        memory nothing else can reconstruct
  --include-session-covered
                        Also synthesize conversations the session producer already recorded
                        (skipped by default: the author's record is there, paying a cold
                        reader for the same conversation is the one thing the registry exists
                        to avoid)
```

## atrium ingest-synthesis

```text
usage: atrium ingest-synthesis [-h]

Index every synthesis record in the registry

options:
  -h, --help  show this help message and exit
```

## atrium curate-screen

```text
usage: atrium curate-screen [-h]

Screen the synthesis registry into a deterministic claim candidate ledger

options:
  -h, --help  show this help message and exit
```

## atrium curate-evidence

```text
usage: atrium curate-evidence [-h] [--as-of AS_OF] candidate_id

Check one screened claim against its indexed sources and latest correction

positional arguments:
  candidate_id   Claim identifier from the screening ledger

options:
  -h, --help     show this help message and exit
  --as-of AS_OF  ISO timestamp with timezone for the correction comparison
```

## atrium curate-extract

```text
usage: atrium curate-extract [-h] [--size SIZE] [--holdout HOLDOUT] [--model MODEL]

Structure a stratified sample of the claim candidate ledger with the local model

options:
  -h, --help         show this help message and exit
  --size SIZE        Working sample size
  --holdout HOLDOUT  Held-out sample size
  --model MODEL      Ollama model to extract with, or codex[:model] for the Codex CLI
```

## atrium curate-reproject

```text
usage: atrium curate-reproject [-h] [--apply]

Refresh claim project names from the index without a model

options:
  -h, --help  show this help message and exit
  --apply     Rewrite the claims ledger
```

## atrium curate-cluster

```text
usage: atrium curate-cluster [-h] [--threshold THRESHOLD] [--neighbours NEIGHBOURS]
                             [--budget BUDGET] [--model MODEL]

Adjudicate the near pairs of the claim ledger into clusters and contradictions

options:
  -h, --help            show this help message and exit
  --threshold THRESHOLD
                        Cosine floor for a pair
  --neighbours NEIGHBOURS
                        Neighbours kept per claim
  --budget BUDGET       Maximum pairs adjudicated
  --model MODEL         Ollama model to adjudicate with, or codex[:model] for the Codex CLI
```

## atrium curate-neighbours

```text
usage: atrium curate-neighbours [-h] [--threshold THRESHOLD] [--neighbours NEIGHBOURS]

Embed the whole candidate ledger and count its near-duplicate pairs

options:
  -h, --help            show this help message and exit
  --threshold THRESHOLD
                        Cosine floor
  --neighbours NEIGHBOURS
                        Neighbours per candidate
```

## atrium curate-publishable

```text
usage: atrium curate-publishable [-h] [--budget BUDGET] [--model MODEL]

Classify each claim as durable knowledge, incident evidence or session mechanics

options:
  -h, --help       show this help message and exit
  --budget BUDGET  Maximum claims judged
  --model MODEL    Ollama model to judge with, or codex[:model] for the Codex CLI
```

## atrium curate-propose

```text
usage: atrium curate-propose [-h] [--budget BUDGET] [--model MODEL]

Place each durable claim on a curated page and write proposals for review

options:
  -h, --help       show this help message and exit
  --budget BUDGET  Maximum claims placed
  --model MODEL    Ollama model to place with, or codex[:model] for the Codex CLI
```

## atrium session-stop

```text
usage: atrium session-stop [-h]

Claude Code Stop hook decision: refuse the stop when the session owes a record

options:
  -h, --help  show this help message and exit
```

## atrium record-session

```text
usage: atrium record-session [-h] --checkpoint ID [--nothing-durable]

Write the running session's own memory record for the checkpoint the Stop hook froze. Stdin is ONE JSON object with exactly these keys:

{
 "type": "object",
 "properties": {
  "title": {
   "type": "string",
   "description": "One line naming the episode's subject, specific enough to pick out of a list."
  },
  "summary": {
   "type": "string",
   "description": "One to three sentences, at most 60 words, in the episode's dominant language. State only outcomes the transcript shows; never a cause, verdict, fix or result it does not show. Leave detail to facts."
  },
  "facts": {
   "type": "array",
   "items": {
    "type": "string"
   },
   "description": "Standalone durable facts a memory exists to keep: decisions with their why, measured numbers, names, versions, paths, gotchas. Empty if the episode produced none."
  },
  "open_ends": {
   "type": "array",
   "items": {
    "type": "string"
   },
   "description": "Work left explicitly unfinished or blocked, if any."
  }
 },
 "required": [
  "title",
  "summary",
  "facts",
  "open_ends"
 ]
}

Write in the episode's dominant language. Keep names, versions, paths, commands and numbers exactly as they appeared; state outcomes, not narration; put decisions with their why and measured numbers in facts; put what was left unfinished or blocked in open_ends; never invent content absent from the session. Secrets are redacted before the write and the accepted record is printed back. Exit 2 names the invalid field so the JSON can be fixed and sent again; exit 3 means the checkpoint is not pending (already consumed, boundary gone, or recording disabled).

options:
  -h, --help         show this help message and exit
  --checkpoint ID    Pending checkpoint ID from the Stop hook
  --nothing-durable  Consume the checkpoint without a record: the interval produced nothing to
                     keep
```

## atrium record-codex

```text
usage: atrium record-codex [-h] --project DIR

Requires CODEX_THREAD_ID and JSON on stdin with title and summary. Optional facts and
open_ends are lists of strings. No transcript or model call.

options:
  -h, --help     show this help message and exit
  --project DIR  Directory inside the project to use for this request
```

## atrium remember

```text
usage: atrium remember [-h] --project DIR [--supersedes RECORD_ID]

Keep one statement in this project's memory, searchable at once.

stdin is one JSON object: {"title": "...", "summary": "...", "facts": [...],
"open_ends": [...]}; facts and open_ends are optional. Write a decision, a
correction, a gotcha or a procedure the way a later session should read it:
self-contained, naming the files, commands and values it is about. Secrets are
redacted before anything is written.

--supersedes RECORD_ID (repeatable) marks an episode this statement replaces,
by the record_id that `atrium context` or `atrium search` printed for it. The
old episode stays searchable as history, ranked after current evidence and
marked with what replaced it.

Select an instance or set ATRIUM_STATE explicitly for standalone use. An
implicit fallback to ~/.atrium is refused before saving the statement.

The JSON receipt names the local registry in `registry`.
`searchable_now` is false when a refresh held the index, or when this computer
has none because a server answers; the statement is already kept and the next
refresh carries it.

options:
  -h, --help            show this help message and exit
  --project DIR         Directory inside the project to use for this request
  --supersedes RECORD_ID
                        An episode this statement replaces (repeatable)
```

## atrium doctor

```text
usage: atrium doctor [-h] [--archive ARCHIVE] [--json] [--segment-inventory FILE] [--publish]

Check whether the memory would answer from a world that still exists

options:
  -h, --help            show this help message and exit
  --archive ARCHIVE     Canonical conversation archive path
  --json                Print checks as JSON (name, ok, severity, fixed code) instead of prose
  --segment-inventory FILE
                        `scribe segments-inventory` JSON overriding automatic segment
                        detection
  --publish             Also publish status/doctor.json atomically. Only the refresh job
                        passes this, at its end: the run costs minutes, too slow for a reader
                        to poll
```

## atrium parity

```text
usage: atrium parity [-h] test

Compare an index rebuilt from a materialized export with --index, read-only

positional arguments:
  test        The rebuilt test index

options:
  -h, --help  show this help message and exit
```

## atrium rekey-synthesis

```text
usage: atrium rekey-synthesis [-h] [--apply] [--repair] [--archive ARCHIVE]

Re-key the synthesis registry onto the schema 2 event id rule

options:
  -h, --help         show this help message and exit
  --apply            Write; otherwise only report the plan
  --repair           Ask the archive which rule each record's ids follow, rather than trusting
                     its stamp
  --archive ARCHIVE  Canonical conversation archive path
```

## atrium erase

```text
usage: atrium erase [-h] [--plan PLAN] [--apply]

Remove what was derived from the conversations an applied scribe erasure plan erased

options:
  -h, --help   show this help message and exit
  --plan PLAN  The applied erasure plan JSON; without it, finish the erasures left pending
  --apply      Delete; otherwise only report
```

## atrium forget

```text
usage: atrium forget [-h] [--restore SELECTOR] [--echoes] [--materialized FILE] [--apply]

Keep records describing retired things as current out of the index, or restore them

options:
  -h, --help           show this help message and exit
  --restore SELECTOR   A record id, a rule, or rule:detail (e.g. retired:OldLedger) to bring
                       back
  --echoes             Select synthesis records written about a lone harness echo instead
  --materialized FILE  Full scribe export-materialized JSONL required by --echoes in segment
                       mode
  --apply              Write the ledger; otherwise only report
```

## atrium repair-index

```text
usage: atrium repair-index [-h] [--apply]

Check the full-text indexes against the records; rebuild an inconsistent one

options:
  -h, --help  show this help message and exit
  --apply     Rebuild a failing index; otherwise only check
```

## atrium compact

```text
usage: atrium compact [-h] [--apply]

Rebuild both full-text lanes and VACUUM, reclaiming deleted rows' space

options:
  -h, --help  show this help message and exit
  --apply     Compact; otherwise only report the file size
```

## atrium search

```text
usage: atrium search [-h] [--limit LIMIT] [--project DIR] [--substring | --words | --dense]
                     query

Search the index

positional arguments:
  query          Question or terms to retrieve

options:
  -h, --help     show this help message and exit
  --limit LIMIT  Maximum results (default: 10)
  --project DIR  Restrict the search to the project containing DIR
  --substring    Match fragments inside words instead of whole words
  --words        Lexical lane only, no fusion
  --dense        Semantic lane only, no fusion
```

## atrium context-plus

```text
usage: atrium context-plus [-h] --project PROJECT --history-chars HISTORY_CHARS
                           [--limit LIMIT] [--max-chars MAX_CHARS]
                           [--lane {auto,words,substring,dense}]
                           query

Retrieve local context and separately show one scored conversation displaced by links

positional arguments:
  query                 Question or terms to retrieve

options:
  -h, --help            show this help message and exit
  --project PROJECT     Directory inside the project to use for this request
  --history-chars HISTORY_CHARS
                        Extra text budget for displaced history (1 to 2000)
  --limit LIMIT         Maximum results (default: 8)
  --max-chars MAX_CHARS
                        Character budget for evidence (default: 16000)
  --lane {auto,words,substring,dense}
                        Choose automatic ranking, whole words, substrings or semantic
                        similarity (default: auto)
```

## atrium mistakes

```text
usage: atrium mistakes [-h] --project PROJECT --directory DIRECTORY [--page PAGE]
                       [--all-lines]

Search one cited failure at a time in the local index. Supply one phrase on stdin or use
--all-lines for several nonblank fragments in any order. Limit input to 500 characters
including internal line breaks. Use the returned note, topic and review_revision with reviewed
procedure.

options:
  -h, --help            show this help message and exit
  --project PROJECT     Directory inside the project to use for this request
  --directory DIRECTORY
                        Indexed review directory, including subdirectories
  --page PAGE           Review directory page, 1 to 64 (default: 1)
  --all-lines           Require every stdin line in one failure (read to EOF)
```

## atrium reviewed

```text
usage: atrium reviewed [-h] --project PROJECT --note NOTE [--revision REVISION]
                       {preference,procedure} topic

Read one reviewed topic from the local index. Copy the exact kind, topic and note from topics.
Pin --revision to review_revision to reject changes. A null review means no unique eligible
entry was selected.

positional arguments:
  {preference,procedure}
                        Type of reviewed statement
  topic                 Exact topic returned by topics or mistakes

options:
  -h, --help            show this help message and exit
  --project PROJECT     Directory inside the project to use for this request
  --note NOTE           Indexed Brain review note path
  --revision REVISION   Require the exact review revision from discovery
```

## atrium follow

```text
usage: atrium follow [-h] [--page {1,2,3,4,5,6,7,8,9,10}] [--target RECORD_ID REVISION]
                     [--via RECORD_ID REVISION PAGE]
                     parent revision

List links from a local note. Markdown queries and fragments are ignored for lookup. A
trailing slash selects index.md. Copy IDs and revisions from the menu. Repeat --via for
intermediate selections with their original page numbers. Use --page for the final menu and
--target to read a destination.

positional arguments:
  parent                Starting note record ID from retrieved evidence
  revision              Exact source revision of the starting note

options:
  -h, --help            show this help message and exit
  --page {1,2,3,4,5,6,7,8,9,10}
                        Page of outgoing links to inspect (default: 1)
  --target RECORD_ID REVISION
                        Read this entry from the selected page instead of listing links
  --via RECORD_ID REVISION PAGE
                        Verify an intermediate menu selection, up to three in order
```

## atrium backlinks

```text
usage: atrium backlinks [-h] --directory DIRECTORY [--page PAGE] [--suggest]
                        [--source RECORD_ID REVISION]
                        record_id revision

List incoming Markdown and wiki links in one indexed directory. Markdown queries and fragments
are ignored for lookup. A trailing slash selects index.md. Use the destination record_id and
source_sha256 from evidence. Follow next_page even on an empty page. To read a source, repeat
the request on the same page with --source and the selected ID and revision.

positional arguments:
  record_id             Record ID of any chunk in the destination note
  revision              Exact indexed revision of the destination note

options:
  -h, --help            show this help message and exit
  --directory DIRECTORY
                        Indexed source directory without a trailing slash, including
                        subdirectories
  --page PAGE           Page of 256 source chunks, 1 to 64 (default: 1)
  --suggest             Flag English or Spanish setup instructions, requirements,
                        dependencies, attributed findings and parenthesized evidence or
                        measurement links. Setup cues include 'Before starting, follow', 'Para
                        empezar, completa' and linked steps such as 'After installing'.
                        Returns unreviewed spans in the redacted source chunk. Use --source to
                        check them.
  --source RECORD_ID REVISION
                        Recheck the link and return a bounded source excerpt
```

## atrium support

```text
usage: atrium support [-h] --project PROJECT [--explain LABEL] [--review-plan]
                      [--timeline {known,effective}]

Preview a correction against the local index without applying it. Supply one reviewed JSON
object on stdin with known_at, effective_at, entries, corrections and proposal. See
docs/evaluations/2026-12-31-temporal-replay.md for the input schema. Use --timeline with
--explain to trace when evidence became known or took effect.

options:
  -h, --help            show this help message and exit
  --project PROJECT     Directory inside the project to use for this request
  --explain LABEL       Show one grounded source chain before and after a proposal
  --review-plan         Group downstream claims by support loss and flag other reviewed chunks
                        linking to the target note. Requires an active proposal against a
                        supported passage for a non-null plan. No changes are applied.
  --timeline {known,effective}
                        Trace changes for --explain LABEL along one clock, excluding the
                        proposal
```

## atrium topics

```text
usage: atrium topics [-h] --project PROJECT --directory DIRECTORY [--page PAGE]

List local project reviews by kind and exact topic. Pass the selected note and review_revision
to reviewed. Follow next_page when present. A warning means the search was incomplete.

options:
  -h, --help            show this help message and exit
  --project PROJECT     Directory inside the project to use for this request
  --directory DIRECTORY
                        Indexed review directory
  --page PAGE           Review directory page, 1 to 64 (default: 1)
```

## atrium navigate

```text
usage: atrium navigate [-h] [--project PROJECT] --provider {agy} [--thorough] [--json] query

Rank curated notes using an external model

positional arguments:
  query              Question or terms to retrieve

options:
  -h, --help         show this help message and exit
  --project PROJECT  Use this project's name as a ranking hint
  --provider {agy}   Send the redacted question and curated page summaries and outlines to agy
  --thorough         Use ATRIUM_NAVIGATE_THOROUGH_MODEL
  --json             Return ranked pages as JSON
```

## atrium prepare-context

```text
usage: atrium prepare-context [-h] [--json]

Add derived context lookup indexes

options:
  -h, --help  show this help message and exit
  --json      Emit preparation metadata as JSON
```

## atrium context

```text
usage: atrium context [-h] [--project PROJECT] [--limit LIMIT] [--max-chars MAX_CHARS]
                      [--lane {auto,words,substring,dense}] [--json]
                      query

Retrieve bounded project and curated context

positional arguments:
  query                 Question or terms to retrieve

options:
  -h, --help            show this help message and exit
  --project PROJECT     Directory inside the project to use for this request
  --limit LIMIT         Maximum results (default: 8)
  --max-chars MAX_CHARS
                        Character budget for evidence (default: 16000)
  --lane {auto,words,substring,dense}
                        Choose automatic ranking, whole words, substrings or semantic
                        similarity (default: auto)
  --json                Emit the shared JSON contract (default)
```

## atrium serve-context

```text
usage: atrium serve-context [-h] [--interval INTERVAL]

Keep the embedder and the vectors resident and answer `context` over a socket

options:
  -h, --help           show this help message and exit
  --interval INTERVAL  Seconds between checks for new vectors (default 60)
```

## atrium recall

```text
usage: atrium recall [-h] [--cwd CWD] [--limit LIMIT] [--archive ARCHIVE]
                     [--refresh-stamp REFRESH_STAMP]

Render this project's session-start recall block

options:
  -h, --help            show this help message and exit
  --cwd CWD             Directory whose project to recall (default: the working directory)
  --limit LIMIT         Maximum results (default: 12)
  --archive ARCHIVE     Canonical conversation archive path
  --refresh-stamp REFRESH_STAMP
                        Path to the last refresh timestamp
```

## atrium file-context

```text
usage: atrium file-context [-h] [--limit LIMIT] path

Print, as JSON, this project's newest episodes that name one file

positional arguments:
  path           File whose project history to inspect

options:
  -h, --help     show this help message and exit
  --limit LIMIT  Maximum results (default: 3)
```

## atrium gaps

```text
usage: atrium gaps [-h] [--days DAYS] [--top TOP]

Report, from the query log, what was asked and not answered, and what was served

options:
  -h, --help   show this help message and exit
  --days DAYS  Window in days (default: 14)
  --top TOP    Maximum entries per list (default: 25)
```

## atrium status

```text
usage: atrium status [-h] [--archive ARCHIVE] [--refresh-stamp REFRESH_STAMP]
                     [--synthesis-registry SYNTHESIS_REGISTRY] [--generation-only] [--lanes]
                     [--days DAYS] [--coverage] [--publish] [--json]

Show what the index holds, and how stale

options:
  -h, --help            show this help message and exit
  --archive ARCHIVE     Canonical conversation archive path
  --refresh-stamp REFRESH_STAMP
                        Path to the last refresh timestamp
  --synthesis-registry SYNTHESIS_REGISTRY
                        Override the synthesis registry path
  --generation-only     Print only the indexed generation, or nothing if a full ingest is
                        required
  --lanes               Report bounded lane usage telemetry
  --days DAYS           Lane usage window in days (1..365)
  --coverage            Also report how many real projects have synthesized memory. Off by
                        default: it scans every record and costs ~44s, and the answer moves
                        slowly
  --publish             Also publish status/refresh.json atomically. Only the refresh job
                        passes this, at its end, so the file has exactly one writer
  --json                Print offline reader diagnostics and available local metrics. With
                        --publish print exactly the published refresh document
```

## atrium synthesis

```text
usage: atrium synthesis [-h] {recent,passes,show} ...

Read what synthesis did: newest records, tokens, passes

positional arguments:
  {recent,passes,show}
    recent              Newest records with model, tokens and counts; tokens per day
    passes              Recent passes from the wrapper's tick log
    show                One record with its synthesized content

options:
  -h, --help            show this help message and exit
```

## atrium synthesis recent

```text
usage: atrium synthesis recent [-h] [--limit LIMIT] [--days DAYS] [--json]

Newest records with model, tokens and counts; tokens per day

options:
  -h, --help     show this help message and exit
  --limit LIMIT  Maximum results (default: 50)
  --days DAYS    Window in days (default: 14)
  --json         JSON output (the only format)
```

## atrium synthesis passes

```text
usage: atrium synthesis passes [-h] [--limit LIMIT] [--json]

Recent passes from the wrapper's tick log

options:
  -h, --help     show this help message and exit
  --limit LIMIT  Maximum results (default: 20)
  --json         JSON output (the only format)
```

## atrium synthesis show

```text
usage: atrium synthesis show [-h] --job-key JOB_KEY [--json]

One record with its synthesized content

options:
  -h, --help         show this help message and exit
  --job-key JOB_KEY  Job key of the saved synthesis record
  --json             JSON output (the only format)
```

## atrium server

```text
usage: atrium server [-h] {init,check,start,rebuild,key} ...

Run the self-hosted memory server

positional arguments:
  {init,check,start,rebuild,key}
    init                Create the server folder and print its source key, once
    check               Report host capacity and sync receipts
    start               Serve the folder until stopped
    rebuild             Build the index again from the folder; a running server keeps
                        answering
    key                 Add, list and revoke access keys

options:
  -h, --help            show this help message and exit
```

## atrium server init

```text
usage: atrium server init [-h] --url URL [--port PORT] [--socket SOCKET] [--threads THREADS]
                          [--words-only] [--data DATA]

Create the server folder and print its source key, once

options:
  -h, --help         show this help message and exit
  --url URL          Address the clients use
  --port PORT        Listen on this port
  --socket SOCKET    Listen on this Unix socket
  --threads THREADS  Server thread count (default: 4)
  --words-only       Load no models
  --data DATA        Server data directory (default: ~/.atrium-server)
```

## atrium server check

```text
usage: atrium server check [-h] [--json] [--data DATA]

Report host capacity and sync receipts

options:
  -h, --help   show this help message and exit
  --json       Print the capacity and receipt report as JSON
  --data DATA  Server data directory (default: ~/.atrium-server)
```

## atrium server start

```text
usage: atrium server start [-h] [--data DATA]

Serve the folder until stopped

options:
  -h, --help   show this help message and exit
  --data DATA  Server data directory (default: ~/.atrium-server)
```

## atrium server rebuild

```text
usage: atrium server rebuild [-h] [--data DATA]

Build the index again from the folder; a running server keeps answering

options:
  -h, --help   show this help message and exit
  --data DATA  Server data directory (default: ~/.atrium-server)
```

## atrium server key

```text
usage: atrium server key [-h] {add,list,revoke} ...

Add, list and revoke access keys

positional arguments:
  {add,list,revoke}
    add              Create a key and print it, once
    list             Active keys and their last use
    revoke           Withdraw a key

options:
  -h, --help         show this help message and exit
```

## atrium server key add

```text
usage: atrium server key add [-h] --allow ALLOW [--source] [--data DATA] name

Create a key and print it, once

positional arguments:
  name           Key name, never the secret value

options:
  -h, --help     show this help message and exit
  --allow ALLOW  read, remember, feedback or sync; repeatable
  --source       The computer whose memory is sent
  --data DATA    Server data directory (default: ~/.atrium-server)
```

## atrium server key list

```text
usage: atrium server key list [-h] [--data DATA]

Active keys and their last use

options:
  -h, --help   show this help message and exit
  --data DATA  Server data directory (default: ~/.atrium-server)
```

## atrium server key revoke

```text
usage: atrium server key revoke [-h] [--data DATA] name

Withdraw a key

positional arguments:
  name         Key name, never the secret value

options:
  -h, --help   show this help message and exit
  --data DATA  Server data directory (default: ~/.atrium-server)
```

## atrium review

```text
usage: atrium review [-h] [--accept ID [ID ...] | --withdraw ID [ID ...] |
                     --withdraw-key NAME]

Run this on the source computer: a decision made on another computer stays there and never
reaches the server. Without a flag, list what waits.

options:
  -h, --help            show this help message and exit
  --accept ID [ID ...]  Accept these record ids
  --withdraw ID [ID ...]
                        Withdraw these record ids
  --withdraw-key NAME   Withdraw every memory this computer holds from the key of that name
```

## atrium connect

```text
usage: atrium connect [-h] [--pages PROVIDER=DIR] url

Remember a memory server; the key is read from standard input, or taken from ATRIUM_SERVER_KEY
and not stored

positional arguments:
  url                   Base URL of the memory server

options:
  -h, --help            show this help message and exit
  --pages PROVIDER=DIR  Folder of a note provider whose pages this computer sends; repeatable
```

## atrium sync

```text
usage: atrium sync [-h] [--confirm-removal] [--full] [--limit LIMIT] [--export DIR]

Send this computer's memory to its server

options:
  -h, --help         show this help message and exit
  --confirm-removal  Allow removing more than a tenth of the server's pages
  --full             Compare every record, receive hosted ones again
  --limit LIMIT      Most records to send in this pass
  --export DIR       Write what would be sent into a new or empty folder instead of sending it
```

# Central memory service

Status: draft, third version, 2026-12-25, waiting for the owner's approval. The
first version is in the Git history; it needed several components and hosts and
was too complex to install. This one includes the corrections of two external
reviews that were confirmed in the code.
Host names, accounts, sizes and costs of a real installation belong in that
installation's private notes, not here.

## Why

One person works from two computers, from hosted agent sessions and from a
phone. Today each computer keeps its own index and exchanges files with the
other, and hosted sessions have no memory at all. The goal is one memory that
every authorized device can read and add to. Atrium is open source, so another
person must be able to install the same thing on their own server or on a
shared one.

## Shape

One program, one data folder, one machine.

```bash
# on the server, as an ordinary user
uv tool install "atrium[server] @ git+https://github.com/syntopica/atrium"
atrium server init           # creates the folder and the first access key
atrium server start          # listens on localhost or on a Unix socket

# on each computer
atrium connect https://memory.example.com
atrium sync                  # sends and receives; meant to be scheduled
```

- It is Atrium itself with a `server` command, not a second project.
- It needs Python, shell access and an HTTPS address that forwards to a local
  port. It needs no root, no container and no database server. Hosting without
  shell access or without long-running processes is not supported.
- Everything it owns is in one folder readable only by its user. Moving to
  another machine is stopping it, copying the folder and starting it there.
- It fits the machine. Reranking stops at a deadline and the rest keeps its
  previous order, as Atrium does today, so a slow host still answers with lower
  quality. `atrium server check` measures the host and says how many candidates
  fit. It changes no setting by itself. A host with too little memory for the
  models can run word search only.
- Processor threads and memory have a configured limit, because the host may
  serve other things.

## Goals

- On a sufficient host, the same results as local Atrium: same data, code and
  models.
- Hosted sessions can search pages, episodes and saved memories, and save new
  memories.
- What a hosted session saves reaches every computer.
- Both computers keep working when the server is unreachable.
- From a clean server to the first authenticated answer takes one person less
  than half an hour with the README. Loading a large memory takes longer and is
  measured apart.

Part 1 does not end the file exchange between two computers. Full
conversations still travel that way, with the episodes, until part 2.

## Not in this design

High availability, a web dashboard, running extraction models on the server,
uploading binaries or raw source files, and its own login system.

It has failed, even if it runs, when: a false statement written by a misled
agent is injected into later sessions as trusted knowledge; private text
appears in a shared space; a credential is uploaded; losing the server loses a
memory older than the last successful sync; a forgotten record comes back; or
answers get worse than local ones.

## Decisions taken by the owner

1. Hosted and phone sessions read everything, always, including personal pages
   and, once uploaded, full conversations.
2. Hosted sessions save memories and, in part 2, edit pages directly.
3. Computers keep a local copy that works offline.
4. Full conversations also live on the server, in part 2.
5. Doubtful junk is kept compressed and out of the search, never deleted.
6. An office machine, and later colleagues, see selected shared content only.

Accepted risk of decision 1: a misled hosted session can leak anything it can
read. Rate limits and logs reduce bulk extraction. They do not prevent the leak
of one sensitive record.

Accepted risk of a shared host: ordinary users of that machine cannot read the
folder, but anyone who gains its administrator rights can read all of it.
Encrypting the disk does not change that while the service runs.

## Approaches considered

- _One program on one host (chosen)._ Simple to install, move and explain.
- _Separate gateway, bridge and dedicated host (first version)._ Smaller
  attack surface, but more parts than one person can maintain or another person
  would install.
- _Data on one host and reranking on another._ Keeps private data off a shared
  host while using its processor. Two machines to run for every installation.
- _Memory only on one computer, exposed through a tunnel._ Disappears when the
  computer sleeps.

## Part 1: search and remember from anywhere

**What is on the server.** Curated pages, episodes and saved memories. The
computers keep the originals. The server's index is built there from what it
receives and can be deleted and rebuilt at any time.

**Sync.** `atrium sync` runs on each computer over HTTPS. Repeating it changes
nothing.

- _Every computer sends_ the episodes and memories that its own index serves
  and the server lacks. Each one travels with its project, because most stored
  episodes do not name it: the local index takes it from the full conversation,
  which the server does not have. What the local index excludes as automation is
  not sent.
- _One computer, named as the source, also sends_ the curated pages and four
  small files that Atrium already keeps or this design adds: the forget ledger,
  the review ledger, the list of excluded conversations and the order of
  preference between extraction recipes. They are sent whole and in one
  direction. Between computers, pages and ledgers keep moving as they do today.
- _Every computer receives_ the memories that hosted sessions saved through the
  server, and adds them to its local Atrium.
- The server computes its own vectors. Sending them is added only if the first
  load proves too slow.

**Deletions.** Absence never deletes an episode or a memory. The forget ledger
does: the server deletes the records it names and refuses them if a computer
that was offline sends them again. A restored record is sent again. Pages follow
a complete list from the source, and a list that would remove more than a tenth
of the pages stops and asks for confirmation. A ledger with fewer events than
the server's copy is refused.

**Import.** A conversation can have several episodes, and today's immediate
save path replaces all rows of a conversation. The server therefore stores
received episodes first and then indexes each affected conversation whole.

**Offline.** Nothing changes on the computers in this part: their full local
Atrium keeps answering prompts and searches. A memory saved offline waits in
the local store and leaves with the next sync.

**Operations for agents.** One MCP address with the tools Atrium has today:
`context`, `search`, `recall` and `remember`. It is a separate adapter over the
same engine; the local one does not change. The hosted adapter accepts no local
paths, and `remember` cannot replace or retire an existing record. A project is
named as Atrium already stores it, or by its short name when only one project
has it. An ambiguous name returns the candidates.

**Access.** One key per device or connected application, sent as a bearer
header.

- A key is 256 random bits, shown once. The server stores only its digest, with
  a name, permissions, creation date and last use.
- `atrium server key add|list|revoke` manages them, only from the server's own
  command line. Revocation takes effect on the next request, also on an open
  connection.
- Permissions are `read`, `remember` and `sync`. A hosted application gets the
  first two. The server checks the permission in every operation.
- Every request needs a key, also from the same machine, because other people
  may have accounts on it. A key never appears in an address.
- On a shared machine the program listens on a Unix socket that only it and the
  web server can open. With a port, another account could take it while the
  program is stopped and collect keys.
- Failed attempts, request size, results and simultaneous requests are limited,
  and the `Host` and `Origin` headers are checked. The log keeps the key name,
  operation, record identifiers, time and size, never the key, the question or
  the returned text. The web server recipe disables body and header logging.

Claude's connectors, Claude Code and the Codex command line accept a key in a
header. ChatGPT does not: it needs OAuth, which is left for later, through an
existing provider.

**Trust.** The server writes into each memory which key saved it, and that field
travels with the record. What a hosted session saves enters every index with its
own role, `unreviewed`. An explicit search finds it at once and labels it. It
gets no vector and does not appear in `context`, in `recall` or in any automatic
injection, on the server or on a computer, until the owner accepts it with
`atrium review`. The decision goes to the review ledger. No agent tool can
accept a memory, and one command withdraws everything a key wrote.

This stops automatic injection. It does not stop an agent that searches, believes
an unreviewed memory and saves its own version of it from a trusted computer.

**Speed.** The program scores candidates for one question at a time, so two
searches at once wait instead of slowing each other down. Automatic lookups on
the computers stay local in this part.

**Credentials in the data.** Before the first send, known gaps in the redaction
are fixed, the pages and episodes are scanned with an independent scanner, and
each finding is cleaned or held back. `atrium sync` and `remember` apply the
redaction to every later write. No check finds every credential.

**Backups.** Pages, episodes, ledgers and accepted memories are on the
computers. Only the memories that hosted sessions saved since the last sync can
be lost with the server. That window is about 15 minutes when the sync runs on a
computer that is always on, and grows while no computer syncs. `atrium server
check` shows the last sync and how many memories no computer has yet. A lost
server is replaced by a new one, new keys and `atrium sync`.

**Done when**

- A person who did not write it installs it on a clean server from the README,
  which has one tested recipe for HTTPS and one for keeping it running after
  logout and reboot.
- The existing acceptance questions lose no more than two answers of 85 and
  two of 88 against local Atrium, measured on the real host.
- With the configured limits, 95% of the answers take under 5 s one at a time
  and under 8 s with two at once, measured in the same run as the quality.
- A real hosted session searches and saves, a revoked key stops working, and a
  wrong or missing key gets nothing.
- A memory saved by a hosted session reaches both computers and is not
  injected before review.
- Deleting the server folder and syncing again gives the same records.
- A computer that was offline while a record was forgotten does not bring it
  back.
- Two episodes of one conversation, sent in separate syncs, are both found.

**Build order.** Each step is usable or can be thrown away without loss.

1. An authenticated MCP address with invented records, tried from a real hosted
   session. If the hosted client does not accept the key, the design changes
   here, before any private data moves.
2. Episodes with their project, sync and deletions, tested between folders on
   one computer.
3. The `unreviewed` role and `atrium review`.
4. The four operations over the real engine, with limits and logs.
5. The credential scan, then the first load of real data.
6. Speed and quality on the real host, and an installation by someone else.

**Way back.** Stop the server and the scheduled sync. The computers have not
lost anything they had, and their previous exchange stays available until the
owner retires it.

## Part 2: conversations and page edits

- Full conversations, in the archive format they already have, compressed.
  Uploaded after the credential rewrite the owner approved: conversations are
  redacted again with the fixed rules, and the previous generation stays on one
  computer until the owner confirms its deletion.
- Hosted sessions edit pages with an expected version. The source computer
  brings each edit into the page repository as an attributed commit. When both
  sides changed the same lines, the repository wins and the edit becomes a
  proposal. Pages about access, security and deployment always take proposals.
- An optional lighter local copy for computers that want to stop keeping the
  full index.

## Part 3: shared spaces

- One subfolder and one index per space, in the same program. A key belongs to
  one space, so a query cannot reach what is not in its index.
- Everything is private until published. Publishing copies one approved version
  of a page. Episodes and conversations are never published.
- A space may be fed by its own page repository instead.

Cleaning and extracting old conversations again needs no server and is a
separate design. "Already extracted" is never a reason to delete one.

# Central memory service

Status: draft for owner approval, 2026-12-25. Host names, accounts, sizes and
costs of a real installation belong in that installation's private notes, not
here.

## Why

One person works from two computers, from hosted agent sessions and from a
phone. Today each computer keeps its own index and exchanges files with the
other, and hosted sessions have no memory at all. The goal is one memory that
every authorized device can read and add to, with strict protection because it
holds private material, and with the option to share selected parts with other
people.

## Goals

- The service gives the same results as the current local Atrium and Brain:
  same data, same code and models, same answers. Everything else in this
  design is secondary to that.
- Any authorized client can search curated pages, episodes and past
  conversations, and can save memories and edit pages.
- The two computers stop exchanging memory with each other directly.
- Both computers keep working when the service is unreachable.
- Conversations are kept, so better models can extract from them again.
- Junk leaves the search, and only provable junk is deleted.
- Shared spaces show other people only what was approved for them.

## Non-goals

- Running extraction models on the server.
- Archiving full transcripts of hosted sessions. They contribute what they
  explicitly save. This is a known gap.
- Uploading binaries or raw source files that pages were written from.
- A web dashboard. A command-line tool covers administration.
- High availability. The local fallback covers an outage.

## Anti-goals

It has failed, even if it runs, when: a false statement written by a misled
agent is injected into later sessions as trusted knowledge; private text
appears in a shared space; a credential is uploaded; a memory exists only on
the server when the server is lost; or answers get worse than local ones.

## Decisions taken by the owner

1. Hosted and phone sessions read everything, always, including personal pages
   and full conversations.
2. Hosted sessions save memories and edit pages directly, without approval
   first.
3. Each computer keeps a light fallback: pages and episodes, word search, no
   models, and a queue for writes made offline.
4. The service has a dedicated host used for nothing else.
5. Doubtful junk is kept compressed and out of the search, never deleted.
6. An office machine, and later colleagues, see selected shared content only.

Accepted risk of decision 1, stated once: a misled hosted session can leak
anything it can read. Rate limits and logs reduce bulk extraction and help
investigation. They do not prevent the leak of one sensitive record.

## Approaches considered

**Where the service runs**

- *Dedicated small server (chosen).* Few accounts and little to attack. Limited
  memory and disk, so models and extraction stay on the computers.
- *Large shared server.* Ample capacity, but many people have accounts on it and
  it hosts unrelated public sites. Rejected, also as a later destination: if
  the small server falls short, move to a larger dedicated one.
- *One of the computers, exposed through a tunnel.* No new host, but memory
  disappears when it sleeps, and a personal computer becomes a public service.

**How clients reach it**

- *One gateway with MCP and a small HTTP interface over the same operations
  (chosen).* Hosted clients need MCP on a public address. Hooks and scripts on
  the computers need plain HTTP.
- *MCP only.* Prompt hooks and offline replay become awkward.
- *Expose the existing resident service.* It trusts every caller and resolves
  projects from the local filesystem, so it cannot be put on a network.

**How shared content is separated**

- *A separate store and index per shared space (chosen).* A query cannot reach
  what is not in its index.
- *Permission filters inside one index.* Curated search ignores the workspace
  today, and links, retirements, counts and rankings can all reveal private
  records. Every retrieval path would need its own filter.

## Components

| Component | Responsibility |
| --- | --- |
| Gateway (new, own repository) | Authentication, permissions, limits, access log, write receipts, MCP and HTTP |
| Atrium | Indexing and retrieval, one resident instance per space, never exposed |
| Scribe | Capture, redaction, conversation archive format and merge |
| Brain | Page format and page checks |
| Bridge (new, on the computers, scheduled by private dotfiles) | Moves pages, episodes and conversation segments between a computer and the server |

The gateway is separate because Atrium does not write pages or conversations.

Atrium needs real changes, not only a new caller. Its resident service answers
context requests only; search, reading and remembering have to be added. It
must accept stable project identifiers, carry origin and review state, serve a
reviewed and a newest version of one page, and import an episode set from a
manifest instead of from a raw archive.

## Data: where it lives and who decides

| Data | Authority | Server | Computers |
| --- | --- | --- | --- |
| Curated pages | The private wiki repository, as today | Page files with their own small history | Full checkout |
| Episodes and saved memories | Append-only set; the union of all copies | Full copy | Full copy |
| Forgotten and withdrawn items | Append-only ledger, applied everywhere | Full copy | Full copy |
| Conversations | Append-only segments owned by Scribe | Full copy, compressed | Full copy on one computer |
| Indexes | None: rebuilt from the above | Built there | Fallback index only, at the end |
| Permissions, shared revisions | The server | Yes | Copy inside the backup |
| Raw sources and binaries | The computers | Never | Yes |

**Pages.** The server holds no credential for the wiki repository. A leaked
server credential would otherwise expose its whole history. The bridge on one
always-on computer sends new page versions to the server, and brings server
edits back as attributed commits. A server edit is visible to all clients at
once and reaches the wiki repository at the next bridge run, every five
minutes. When the same lines changed on both sides, the wiki version stays, the
other becomes a proposal, and the owner is told. Nothing is discarded.

**Episodes and memories.** Records are never edited, and copies merge by union.
One record name can still hold two contents: an episode is named by its inputs
and recipe, not its text, and a memory's name leaves out its date. The rule for
two contents under one name is:

- They differ only in dates: keep the earliest.
- One came from a newer redactor: keep that one.
- Otherwise: keep both, serve the one received first, and report it.

The server receives a manifest from the computers with the eligible episodes,
their stable project identifiers, exclusions, forget decisions and
replacements. It must not try to derive those from its own state. Upload is
accepted only when record identities and per-project counts match the manifest.

**Conversations.** Scribe stays the owner. Its segment inventory, receive,
generation seeding and verified erasure already exist and are reused as they
are, with the server as one more installation. Segments are compressed by the
server's filesystem, so their format and digests do not change. Only the active
generation is uploaded. The second computer may drop its full copy only after a
verified server copy, a verified backup and the owner's confirmation at that
moment.

The server indexes conversation text by words, without vectors, with the same
admission rules as a local index. What those rules leave out stays readable in
the conversation.

## Operations

| Operation | Notes |
| --- | --- |
| `context` | Bounded evidence for a question, as `atrium_context` today |
| `search` | Pages and episodes; conversation text only when asked for |
| `read_page`, `read_conversation` | By identifier; conversations are paged |
| `remember` | Appends one memory; no `supersedes` in the first version |
| `edit_page` | Page identifier, expected version, and the change |

Projects are named by stable identifiers held by the server, never by client
paths. Each write carries an operation identifier. Repeating it returns the
first receipt. A write is acknowledged only once it is on disk.

Page edits keep the page format checks. They are refused when the expected
version is old, when they delete a page or remove most of it, or when they
touch configuration, sharing settings or anything that is not a page.

## Trust in what agents write

Reading and writing stay direct, as decided. What changes is what enters a
session without being asked for.

- Every memory and page version records its origin: a computer, a hosted
  authorization, automatic extraction, or a member of a shared space. For
  hosted clients and members the gateway sets it from the credential, and the
  client cannot choose it. The computers are trusted to report the origin of
  what they relay. The service cannot tell the owner from an agent working on
  the owner's computer, and does not claim to.
- Reviewed is a separate mark. Text from a computer counts as reviewed, as
  today. Text from a hosted agent does not, until the owner reviews it.
- Unreviewed text is searchable at once and labelled. It is not injected
  automatically. For an edited page, automatic injection uses the last reviewed
  version, and explicit reads use the newest.
- The same holds on the computers. A hosted edit does reach the wiki
  repository, and opening the file shows it. The review marks travel with it in
  an append-only ledger, and Atrium applies them wherever it injects text,
  fallback index included. This has to work before hosted writes are switched
  on.
- If a conversation retrieved unreviewed text, episodes extracted from it are
  unreviewed until that text is reviewed. This marks too much rather than too
  little. It relies on the labels in retrieval results, so text copied by hand
  is not traced.
- Pages about access, security, deployment and retirements are protected. A
  hosted edit to one becomes a proposal.
- Review is a batch command that shows the differences and accepts or reverts.
  Reviewing is never needed for the text to be found.
- One command withdraws everything a given authorization wrote.

## Access and security

**Identity.** The computers use the private network with one revocable
credential each. Hosted and phone clients use the public address and sign in
through an existing OAuth provider with a passkey. The gateway does not
implement its own OAuth server. Each connected application is a separate
authorization with its own expiry. Whether single hosted sessions can be told
apart is tested, not assumed.

**Checks.** Every request is checked for issuer, audience, expiry, client,
space and permission, and against a revocation list on the server, so removal
takes effect at once.

**Network.** Only the public MCP address and its sign-in metadata are public.
Administration, bridge traffic and the HTTP interface stay on the private
network. Access to the host itself is never narrowed without the owner.

| Threat | Answer |
| --- | --- |
| Stolen token | Short life, revocation on each request, rate and volume limits, alert on unusual use |
| Host intrusion | Dedicated host, no wiki or cloud credentials on it, encrypted data volume, backups it cannot delete, rebuild from the computers |
| Another person with access | No other accounts on the host |
| Page or conversation that gives orders | Returned as evidence with origin; no automatic injection until reviewed; protected pages |
| Lost device | Revoke that one credential |

**Encryption.** Traffic uses TLS. Data sits on an encrypted volume that an
always-on computer unlocks over the private network after a restart. Until
then, clients use their fallback. This protects discarded disks and provider
snapshots, not a running compromised host.

**Logs.** Who, which operation, which record identifiers, when and how much.
Never the question or returned text.

**Credentials in the data.** No check finds every credential. The gate lowers
the risk before upload:

1. Fix the known gaps in the redaction of Scribe and Atrium, with synthetic
   test cases.
2. Rewrite the canonical local data with the fixed redaction, so both computers
   and the server hold the same bytes. Conversations use Scribe's existing
   redaction plan, which keeps event identifiers and so keeps the links from
   episodes. Pages are corrected with ordinary commits, and episodes under the
   rule above. Pages that hold credential references keep them.
3. Scan the result with an independent scanner.
4. Hold back every flagged item until it is cleaned. Sample unflagged items.
5. Apply the same gate to each later upload and each write.

Step 2 changes the original conversations: a removed credential cannot be read
from them again. The previous generation stays on one computer, never
uploaded, until the owner confirms its deletion.

Prompts are redacted on the computer before being sent as questions. The server
receives a clean copy without repository history. Whether to rotate a
credential found this way is asked case by case.

## Shared spaces

- Everything is private until published.
- Publishing copies one approved version of a page into the space. Later edits
  stay private until published again.
- The check before publishing covers title, metadata, links and embedded text.
- Episodes and conversations are never published. A written summary can be.
- A space may instead be fed by its own repository, separate from the private
  one. That repository is then the authority, and the bridge syncs it with the
  same rules as the wiki. The server holds no credential for it either.
- Members have read, or read and write, inside that space only. Their edits
  never touch private pages.
- Withdrawal takes effect at once on the server. Copies people already have
  cannot be recalled.

## Conversations: better extraction and less junk

This work needs no server and can start before it.

**Keep the source.** Every episode links to its conversation. The original is
kept compressed, because no known method proves that a summary is complete, and
a better model cannot recover what an earlier summary left out.

**Fill the gaps.** Real conversations without an episode come first, starting
with those where a person wrote several messages.

**Check what was saved.** One model writes questions from the original
conversation. A second answers them using only saved episodes and pages. The
questions it cannot answer show what is missing, and that conversation is
extracted again. This measures loss. It is not a guarantee.

**Extract again with better models.** Episodes already record their model and
recipe. A new model runs first on a fixed sample and is compared blind with the
current episodes, counting invented facts and missing ones. Only a winner
replaces them, weakest models first. The earlier version is kept until the new
one passes the check. Every run has a quota ceiling and stops at it.

**Clean up.**

| Group | Test | Result |
| --- | --- | --- |
| Provable junk: machine jobs, no content, exact copies | Fixed rules, no model | Report, 30 days in quarantine, then deleted |
| Doubtful | Two different models, separately, find nothing worth keeping | Out of the search, kept compressed, judged again by later models |
| Everything else | None | Kept |

A conversation where a person took part is never provable junk unless it is an
exact copy. "Already extracted" is never a reason to delete. Each deletion run
shows its counts and a sample, and needs the owner's confirmation.

Deletion stays a Scribe operation. It produces a new generation, which the
other copies receive as a whole, and Atrium erases the same identifiers from
its episodes and index. Backups are not edited: a deleted item disappears from
them when they expire, after 90 days. A restore applies the ledger and the
erasure plans before it serves anything.

This narrows `docs/designs/memory-lifecycle.md`: its `distilled` rule still
takes raw records out of the index, but does not lead to deleting the archive.

## Working offline

The prompt hook asks the server with a short time limit, then uses the fallback
index and says so. Writes go to a local queue and are sent later with their
operation identifiers. The server answers each with a receipt, a conflict or a
refusal. Refused writes stay visible until handled.

## Backups and recovery

- New server-side writes are copied to an always-on computer every 15 minutes.
- A daily encrypted backup goes to another provider or location. The server's
  credential can add to it but not delete from it. The key is kept outside the
  server.
- The backup includes the vectors. They can be rebuilt, but not quickly on a
  small server.
- Targets: at most 15 minutes of writes lost while the always-on computer is
  running, and four hours to restore on an empty host.
- A full restore is tested before real data arrives, then every three months.

## Quality and speed

Before any switch, the existing acceptance questions, plus some whose answer
exists only in a conversation, run against local and server retrieval. The
server must not lose an answer found locally. Until conversations are uploaded
in phase 6, the conversation-only questions are left out and the first computer
keeps answering those locally.

Targets, to be measured on the real host with synthetic data at full size: an
automatic prompt lookup under 2 s and an explicit search under 5 s in 95% of
cases, and service memory under 6 GB, including during a rebuild. At most one
reranking and two searches run at once, and the rest wait their turn.

Reranking is part of the result, not an extra: earlier evaluations score
clearly lower without it. The host is accepted only if it reranks as many
candidates as a computer does today, within the time targets. If it cannot,
the answer is a larger dedicated host, not a shallower search.

The same reranking model gives slightly different scores on different
processors, because the runtime picks different calculation routines. The
acceptance check therefore compares how many questions are answered and how
high the right answer appears, not the raw scores or an identical order.

## Heavy work

Some jobs can take a whole machine: extraction with models, computing vectors,
indexing, compacting and rebuilding.

- Extraction and archive capture stay on the computers, under their existing
  locks, low priority, stall guards and quota ceilings.
- Only one computer prepares data for the server. It sends the vectors it has
  already computed, so the server computes them only for what hosted clients
  write.
- Server indexing handles changed records only, as a separate low-priority
  process, one job at a time, with a hard limit on processor and memory. If it
  exceeds the limit, that job dies and the search service does not.
- Compacting and rebuilding run at night on a second copy of the index, which
  replaces the first only when it is complete and checked.
- A job that stops making progress is stopped and reported. Free memory, disk
  and the duration of each job are watched, with an alert.

## Phases

Each phase has its own plan and is approved before it starts.

| Phase | Result | Done when | Way back |
| --- | --- | --- | --- |
| 1. Prepare the host | Clean dedicated server | Reranking speed measured on it with invented text before anything is wiped; existing content reviewed and copied; owner confirms the wipe; base security checked | None after the wipe: the copy is the way back |
| 2. Synthetic service | Gateway and sign-in with invented data | Real hosted, phone and command-line clients can read and write; isolation, load and revocation tests pass | Delete it |
| 3. Clean export | Local data rewritten; pages and episodes uploaded with manifest and backups | Gate passed, manifest equal, restore on an empty host works | Delete the server copy |
| 4. One computer reads | Server answers compared in the background | Quality and speed targets met | Setting back to local |
| 5. Hosted and phone read | Pages and episodes | Log, limits, revocation and alerts verified | Revoke; what was read cannot be recalled |
| 6. Second computer and conversations | Both use the server; conversations uploaded after the gate | Outage and reconnection tests pass; hosted sessions can open a conversation | Direct exchange stays available, switched off |
| 7. Hosted writes | Memories first, then page edits | Origin, review, conflicts and mass withdrawal verified | Withdraw by authorization |
| 8. Office | One shared space | Private changes never alter restricted answers | Revoke the space |
| 9. Retire duplicates | Full local indexes and direct exchange removed | Forced failures and a restore pass; owner confirms | Rebuild the index from local data |

The conversation work runs beside these: gaps, then the check, then new
extraction, then cleaning. New extraction waits for the rewrite in phase 3, and
cleaning waits for a verified backup.

## Tests that must exist

- Isolation: two invented spaces with unique words, links and retirements.
  Adding private records changes nothing in the restricted answers, including
  errors and counts.
- Poisoning: a hosted write never appears in automatic injection before
  review, on the server or on a computer, not even after a new extraction or an
  index rebuild.
- Two contents under one record name follow the rule, whatever the order of
  arrival.
- A deleted conversation does not come back after a sync or a restore.
- Repeated, interrupted and offline writes produce exactly one record.
- Revocation takes effect on the next request.
- Killing the service during a rebuild loses no acknowledged write.
- Synthetic credentials in every known format are stopped at the gate.

## Left to the builder

Language and framework of the gateway, within the ecosystem's file rules; the
OAuth provider, chosen in phase 2 by what the real clients accept; storage
layout and compression settings; exact limits; and the working names used here.

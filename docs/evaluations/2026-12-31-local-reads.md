# Local reviewed memory and direct links

These experimental commands run only when explicitly invoked. Each opens the admitted local index read-only and pins one snapshot. They do not use hosted fallback, call a model, change context selection or execute retrieved text. The snapshot can lag reality. Check freshness and verify operational claims independently.

## Read a reviewed topic

```sh
atrium reviewed preference format --project . --note reviews/format.md
atrium reviewed procedure quoted-csv --project . --note reviews/quoted-csv.md
```

The operator chooses one complete, trusted Brain note per topic. Use the indexed relative path, including any instance prefix. Its entire content must be one JSON object in one note chunk (up to 2,000 characters), without a heading or code fence. The source remains in the curated layer. Normal note ingestion rebuilds it. Like other indexed notes, the note itself can appear in ordinary search. Keep sensitive data out of it. Atrium never creates or updates it. The reader cannot reconcile competing files or verify that the operator included all exceptions.

Here is a synthetic preference with placeholder IDs. Use the exact project root as stored by Atrium, with the home prefix represented by `[HOME]`. A worktree resolves to its main repository. History citations require an exact workspace match, so sessions recorded under a subdirectory abstain.

```json
{
  "kind": "preference",
  "topic": "format",
  "entries": [{
    "project": "[HOME]/p/example",
    "reviewed": true,
    "observed": "2026-12-01T10:00:00Z",
    "effective": "2026-12-01T10:00:00Z",
    "expires": null,
    "withdrawn": null,
    "choice": {"record_id": "example", "revision": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "start": 0, "end": 8}
  }]
}
```

Use a returned record ID and its exact source_sha256 as revision. Offsets are zero-based, half-open characters in the **full redacted record**. Each excerpt is limited to 2,000 characters. Preferences may cite a user passage or a curated note. A global fallback (`*`) may cite only a curated note. A unique active project entry takes precedence. An unresolved effective date, unapproved entry, conflict or broken citation blocks fallback. Observation and effective dates are inclusive. Expiry and withdrawal are exclusive. All supplied instants require offsets.

For a procedure, use kind `procedure` and an exact condition as topic. Replace `choice` with three citation objects named `success`, `failure` and `check`. An optional fourth citation named `stop` identifies an explicit stop condition. It must differ from each of the other three citations. Older reviews without it remain readable. Absence of a stop condition gives no permission to act. The reviewer attests that the two distinct actions were tried under that condition and judged by the same cited check. Only project-local user and assistant passages qualify. The result is a proposal for human review. The reader checks provenance and distinct text, and relies on the reviewer for the meaning of each outcome.

A null review means abstention. An unavailable index, malformed review, wrong topic, ineligible origin or stale citation yields a generic error and exit 1. Treat both outcomes as no usable evidence. The returned review ID and revision identify the selection source.

## Follow one curated link

```sh
atrium follow "$ROOT_ID" "$ROOT_REVISION"
atrium follow "$ROOT_ID" "$ROOT_REVISION" --target "$TARGET_ID" "$TARGET_REVISION"
```

Start from a curated context hit. Use its record_id and source_sha256. The menu exposes paths and pinned chunk references only. Select an entry by its record_id and revision. Both commands resolve up to 50 direct chunks per page through the existing same-provider link resolver. The resolver inspects the first 50 link matches in the root. Long destinations can occupy multiple slots. When the menu includes `next_page`, pass its number with `--page` both to list the next page and to read a target from that page. Page ten is the limit. A truncation warning there means some chunks remain unreachable. A changed index can move a target between pages. Refresh the menu if the read fails. The second call rebuilds the menu and returns just the requested redacted chunk. Missing edges, changed revisions and arbitrary record IDs fail closed. No URL or filesystem target is opened. As in context, curated notes are shared across projects.

## Evidence and limits

```sh
uv run --extra server pytest -n0 -q tests/test_local_reads.py tests/test_feedback_activity.py tests/test_capability_controls.py tests/test_capability_replay.py
uv run --extra server python -m benchmarks.capabilities.controls
HF_HUB_OFFLINE=1 ATRIUM_THREADS=4 uv run --extra server python -m benchmarks.capabilities.replay .benchmarks/retrieval-2026-12-28
```

The CLI fixture reached all seven sibling destinations when supplied the correct menu selection. It rejected a changed parent, a changed target and an unrelated note. Ordinary context evidence matched before and after the reads. The [frozen replay](2026-12-31-capability-trials.md) again recovered 23/23 answerable sets with fusion and returned evidence on 5/5 negatives. All 26 simulated full-menu reads were unhelpful. Neither test measures how reliably an agent chooses a destination.

The private activity report now separates judgments at rank one and requests containing both helpful and irrelevant results. Neither a mixed request nor a mixed revision licenses a global penalty. A stale first result needs a verified disputed span and replacement. Keep independent paired tasks, negative questions, cross-project isolation, linked-only recall, latency and token costs in the promotion decision. No defaults change here.

### Repository link replay

Run `uv run --extra server python -m benchmarks.capabilities.repository_links` in a checkout containing commit `c5238f1`. The replay indexes that revision's 65 Markdown documents under docs in memory. An independent expression selects literal relative Markdown paths to existing documents, ignoring fragments and self-links. Each unique source chunk and target path counts once. Of 822 chunks, 61 contained eligible links. The first page allowed 91 of 92 destination reads. A single additional page recovered the missing evaluation from the December 28 retrieval plan. The matching rule knows the correct destination in advance. It tests reachability and revision consistency, not passage quality or answer selection.

### Incoming link replay

The [backlinks command](../retrieval.md#find-incoming-links) adapts [Obsidian's linked mentions](https://obsidian.md/help/plugins/backlinks) to a local, revision-checked menu. The same repository replay reverses the independently labeled edges and queries every destination, including those without incoming references. It reads each selected source again with both revisions pinned. All 92 source chunk and destination path pairs were recovered. No returned pair fell outside the labels. Scanning 822 chunks took a median of 64.4 ms per destination in memory on one run, excluding CLI startup and source reads. The replay still recovered 92 direct links and 204 two-edge paths in the forward direction.

The sample measures literal links within one documentation tree. It cannot establish whether a citing note endorses the decision or whether an agent chooses the right source. Run `uv run --extra server pytest -n0 -q tests/test_backlinks.py` for repeated links, directory boundaries, shadowed paths, third-party exclusions, pagination and stale revisions.

### Dependency suggestions

The [suggestion pass](../retrieval.md#suggest-dependencies-for-review) tests the explicit language approach from the [capability study](../studies/2026-12-31-memory-capabilities.md) alongside revision-checked links. The first dependency phrases matched none of the 92 frozen references. Inspection showed that some reports use the linked study as the subject of a sentence. Adding an attribution rule highlighted six source and destination pairs, all reported findings. All six links resolved again. The same documents informed the rule, so this measures coverage on development examples. It gives no independent estimate of precision or recall.

Run `uv run --extra server pytest -n0 -q tests/test_dependency_suggestions.py` for bilingual cues, redacted positions, stale selectors, negation, questions, code fences, the link limit and a shadowed destination. Run the [repository replay](#repository-link-replay) to compare suggestions with verified links.

### External citation replay

On 2027-01-01 we labeled 24 English links in seven documents from Tadu and Codeality before running the baseline. The [manifest](../../benchmarks/capabilities/citation_cases.json) pins Git revisions, paths, line numbers and expected reasons. A null label marks a control. The sample includes one wrapped requirement, two evidence citations and four measurement sources.

With local Git checkouts named `tadu` and `codeality` beside Atrium, run the following from the Atrium root.

```sh
uv run --extra server python -m benchmarks.capabilities.citation_replay ..
```

Each case uses an in-memory index with the original paragraph and a placeholder at the verified destination path. A match requires the correct reason and a span containing the exact resolved link in the redacted chunk. If a revision is unavailable, fetch the pinned history into the corresponding checkout. An unresolved or ambiguous link stops the run.

Revision `3d49c0a` matched 0 of 7 positives. After tuning on these misses, the rules matched 7 of 7 with the expected reasons. Both runs left all 17 controls unflagged. The original 92-link replay still produced six attributed findings. These are development results on selected examples. The labels lack independent human review and the external sample does not measure Spanish coverage.

### English and Spanish course links

The [course replay](../../benchmarks/capabilities/course_links.py) reads 44 lesson READMEs from [Microsoft's pinned course revision](https://github.com/microsoft/generative-ai-for-beginners/tree/899f0de456385848e639b37ec639ad6ea097f97a). From Atrium, pass the path to a local Git checkout containing that revision. If Git cannot read the commit, fetch its history in the course checkout.

```sh
uv run --extra server python -m benchmarks.capabilities.course_links ../generative-ai-for-beginners
```

The replay checks each relative Markdown link with a query against the Git tree. It indexes placeholder destinations in memory and tests the actual resolver on the source line and up to three preceding lines. This isolates path handling from document chunking and page limits.

| Language | Resolved at `7fd1b29` | Resolved after query handling | Setup hints before tuning | Setup hints after tuning | Navigation controls flagged after tuning |
| --- | ---: | ---: | ---: | ---: | ---: |
| English | 0/52 | 52/52 | 0/3 | 3/3 | 0/3 |
| Spanish | 0/32 | 32/32 | 0/3 | 3/3 | 0/3 |

We measured the original suggestion rules after restoring path resolution. Then we added `setup_instruction` using the missed examples. The labels cover three translated pairs of setup directions and three pairs of navigation controls. The other 72 links count only toward resolution. These small, related development samples cannot establish general precision or recall.

### Full lesson replay

The [lesson replay](../../benchmarks/capabilities/lesson_replay.py) indexes 19 complete lesson READMEs per language from [a separate course revision](https://github.com/microsoft/AI-Agents-for-Beginners/tree/f0de570ad689264df1af32b379bc1c1fce498363). Run it from Atrium with a local Git checkout containing that commit.

```sh
uv run --extra server python -m benchmarks.capabilities.lesson_replay ../AI-Agents-for-Beginners
```

Each language gets a disposable in-memory index. The replay follows all backlink pages for the setup guide, reopens each source by revision and checks whether a `setup_instruction` span covers the exact occurrence. The JSON groups lesson and line numbers by label and outcome. A `missing` link failed resolution. A `silent` link resolved without a setup hint. A `flagged` link received a hint. Fetch missing Git history before retrying. Investigate incomplete selections or changed link order before comparing scores.

| Language | Resolved occurrences | Instructions at `02fd788` | After tuning | Navigation flagged after tuning | Other references |
| --- | ---: | ---: | ---: | ---: | ---: |
| English | 17/17 | 5/10 | 10/10 | 0/2 | 5 |
| Spanish | 16/16 | 4/10 | 10/10 | 0/2 | 4 |

We labeled ten paired directions to complete setup or configure a project and two paired navigation links before scoring. The nine other references include descriptions and conditional troubleshooting. We excluded them from both rates. The baseline missed introductory clauses, wrapped installation steps and the plural Spanish article `las`. A broader Spanish verb also flagged a description in lesson 11, so we left that verb out.

Only the baseline used unseen documents. The revised rules used these examples during development. The labels have no independent human review and the translations share source material.

### Installation replay

The [installation replay](../../benchmarks/capabilities/installation_replay.py) tests links to installation steps outside the course repositories. Use local Git checkouts named `fastapi` and `transformers` beside Atrium with the pinned [FastAPI](https://github.com/fastapi/fastapi/tree/f36b866a78e6593d2d29ea61cf679a543ea81cb7) and [Transformers](https://github.com/huggingface/transformers/tree/bca8e2bce57fcb10b418a54c37b8585d35449c16) revisions available. From Atrium run

```sh
uv run --extra server python -m benchmarks.capabilities.installation_replay ..
```

The [manifest](../../benchmarks/capabilities/installation_cases.json) labels each reference before scoring. The replay indexes complete source and destination documents in memory, reopens each backlink by revision and checks its redacted offsets. Output groups file and line numbers by label and outcome. A missing link counts separately from a resolved control that stayed silent. If Git cannot read a revision, fetch the pinned history. If a fixture fails, check the selected line and chunk boundaries before interpreting scores.

| Sample | Resolved at `f2884e4` | Resolved after fix | Installation hints before | Installation hints after | Controls flagged after |
| --- | ---: | ---: | ---: | ---: | ---: |
| FastAPI English | 6/7 | 7/7 | 0/1 | 1/1 | 0/6 |
| FastAPI Spanish | 6/7 | 7/7 | 0/1 | 1/1 | 0/6 |
| Transformers English | 9/9 | 9/9 | 0/2 | 2/2 | 0/7 |

Both missing references pointed to `tutorial/`. The baseline left all 17 resolved controls silent. The revised rules recognize linked installation actions and explicit install directives. The four positives include one translation pair. We used the misses for tuning, so only the baseline measures the frozen rules on fresh examples. The labels have no independent human review.

## Keep the linked page and inspect displaced history

```sh
atrium context-plus "mail routing" --project . --history-chars 400 --lane words
uv run --extra server pytest -n0 -q tests/test_context_plus.py tests/test_history_reservation.py tests/test_combined_history.py
uv run --extra server python -m benchmarks.capabilities.combined_history .benchmarks/scoped-2026-12-30
```

This experiment runs local retrieval once. It bypasses the hosted and resident readers and can incur cold model startup. The `context` field uses the ordinary local ordering, limit and character budget. The separate `history_supplement` field allows at most one extra passage with its own required budget of 1–2,000 characters, excluding JSON metadata. Inspect the main response's warnings and freshness for both fields. An unavailable index returns exit 1 and a null supplement. An empty supplement does not mean history has no answer.

The last two selected slots must be links from the same parent and the page must contain no history. Skip further siblings and inspect only the next direct candidate. It must be scored history with no retirement or supersession mark. Partial reranking can qualify an already scored candidate. An unscored tail cannot qualify. The ordinary context command and hosted service never request this operation.

### Saved conversation labels

The [scoped comparison](2026-12-30-scoped-candidates.md) retained the original and reservation orders. The aggregate replay checks that changed lists differ only by a final link replaced by history. It counts the union of the original page and that extra conversation. No private text or record IDs are emitted.

| Scoring | Questions | Original hits | Extra reads | Additional hits | Combined hits |
| --- | ---: | ---: | ---: | ---: | ---: |
| 24 pairs | 204 | 141 | 5 | 3 | 144 |
| Up to 64 pairs | 204 | 152 | 4 | 1 | 153 |

This is an estimate of conversation reach on previously studied candidates. The files cannot establish whether the new excerpt answers the question. Keeping all original IDs guarantees no removal by construction, while adding a passage can still distract the reader. These results do not meet the independent promotion gate.

On the synthetic seven-link fixture in tests/test_context_plus.py, 100 alternating pairs after two warmup pairs retained identical main evidence. With a 400-character allowance, the supplement contained 84 text characters and serialized to 672 bytes with Python's default JSON encoder. Median in-process time went from 1.583 to 1.776 ms and p95 from 1.692 to 1.868 ms. The run used words and fixed scores. It excludes inference, transport and process startup.

### Verify a path across multiple notes

The [ByteRover comparison](../studies/2026-12-31-memory-capabilities.md#repository-inventory) raised the cost of one additional level. A reader can now name an intermediate chunk without including its text in the answer. Starting with a root menu, select a chunk by ID, revision and the page that offered it. List its links, then read one destination.

```sh
atrium follow "$ROOT" "$ROOT_REV" --via "$MIDDLE" "$MIDDLE_REV" 1
atrium follow "$ROOT" "$ROOT_REV" --via "$MIDDLE" "$MIDDLE_REV" 1 --target "$END" "$END_REV"
```

Repeat `--via` in order for up to three intermediate selections. Each takes its own page number. The separate `--page` selects the final menu. Every request rebuilds each named edge in one read snapshot. The response includes the intermediate selectors as `via`. An unlinked chunk, a repeated record, a stale revision or a wrong page fails the read. An intermediate menu omits already visited records. A root-only call keeps the direct behavior.

On the same frozen documentation, `uv run --extra server python -m benchmarks.capabilities.repository_links` reached 92 of 92 direct destinations and 204 of 204 two-edge paths. Each path counts a root chunk, a particular linked intermediate chunk and a distinct final document outside the root and intermediate documents. Only 27 of the 204 final documents also had a direct link from that root chunk, counting each path separately. Median time for the final two-edge read was 1.89 ms in one in-memory run, including revalidation and excluding menu discovery. The replay supplies the right selections. It measures reachability only.

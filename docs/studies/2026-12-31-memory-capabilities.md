# What happens after a memory is retrieved?

31 December 2026 · Atrium baseline `de2c384`

**Start with a local explanation for one missing passage and a separate check of task success.** Both can be tested without changing ranking. The [November survey](memory-projects-2026-11.md) explicitly limited itself to open problems. The [December comparison](../evaluations/2026-12-28-retrieval-landscape.md) examined six retrieval designs. That approach can improve known problems while overlooking capabilities with no ticket yet.

## Scope and evidence

The inventory covers the 22 named systems recovered from the October survey history, plus 19 repositories drawn from later studies, related retrieval engines, agent frameworks and searches for outcome feedback. The first 22 rows reproduce the historical cohort by name, using current public repositories including ByteRover CLI for Cipher. This is a bounded sample. A repository can be a redirect, a component or a research prototype. It is not necessarily a separate product.

I retrieved the linked files at fixed commits. **Code** means inspection of a specific implementation or prompt. **Docs** means a project claim or pointer only. No external system ran on the private corpus. A gap means I found no equivalent in the reviewed Atrium workflow. Partial means an adjacent capability already exists. The last column is an assessment or proposed test, never a comparative performance result.

## Decisions and tests

### 1. Explain why one expected passage was missing

[MemOS by Markgatcha](https://github.com/Markgatcha/memos/blob/a2e30a68004fa5746297387bbee82e3f1966f558/docs/recall-inspector.md) documents a recall inspector. Atrium's [journal](../../atrium/telemetry/query_event.py) stores final evidence and [step totals](../../atrium/telemetry/compact_steps.py). [Gaps](../../atrium/gaps/is_gap.py) detects empty or weak complete searches. A strong wrong answer can escape that rule. A [manuals study](../evaluations/2026-12-29-support-and-abstention.md) found an unanswerable question scoring 0.98.

Extend the December stage-tracing proposal with a local replay for **one known revision**. Use a frozen index, recorded settings and an authorized expected passage. Distinguish missing source, wrong scope, absent candidate, lost rank, link displacement, excerpt clipping and unfinished search. Return unknown when the original state cannot be reconstructed. Never expose the existence of an out-of-scope record to a hosted caller.

Seed one failure per stage and a successful control. Require correct attribution on every fixture, identical returned results with tracing disabled and no new raw text in logs. The [scoped candidate study](../evaluations/2026-12-30-scoped-candidates.md) found 204/302 answers with the answer project supplied versus 133/302 without it. The snapshots differed slightly and the correct project was supplied. This is a diagnostic lead, not a production gain.

### 2. Separate retrieval quality from task success

[Atrium feedback](../retrieval.md) already supports explicit judgments, hosted preferences, missing evidence, citation observations and reversible review. The [offline evaluator](../evaluations/2026-12-31-feedback.md) measures passage coverage. A useful fact can accompany a failed task. A passing test can accompany an ignored result.

Markgatcha's MemOS compares used and unused memories. MemTensor's similarly named local plugin gathers repair evidence. Cognee can propagate weights. These are three different operations. Start with an offline experiment comparing identical tasks with and without selected evidence, randomize order in fresh sessions and fix the tool budget. Predeclare an independent check such as a test command or a blinded judgment. Record explicit use, unknown use, pass, partial and fail separately. A citation alone establishes none of them.

Report paired wins, losses, cost and stale actions by project and language. Include a helpful passage followed by a tool failure and an irrelevant passage followed by success. Never assign task credit to every returned record. Observational correlations cannot establish causality. Keep the existing prospective ranking gate and avoid new hosted collection.

### 3. Ask two different historical questions

Graphiti separates validity and expiry metadata. Hindsight accepts a time window for a retrieval arm. Atrium already has [offline temporal review](../evaluations/2026-12-28-temporal.md) and [dated passage decisions](../../atrium/feedback/passage_history.py). Neither reconstructs a past index. The [context tool](../../atrium/adapters/atrium_context.py) lacks paired effective-time and knowledge-time controls.

Test a May policy corrected in June with retroactive effect. A May observer should see the original. A July observer asking what applied in May should see the correction. Repeat with a withdrawal, an unknown date, a linked note and a later synthesis. Require zero future disclosures across all lanes, explicit uncertainty for missing revisions and unchanged present-day controls. Start with fixtures before promising historical reconstruction.

### 4. Show which other statements a correction affects

[Passage review](../../atrium/feedback/passage_history.py) resolves each passage separately. Borrow the idea of inspecting related notes from A-MEM and source tracking from LightRAG. A reviewer's question is whether a superseded passage still supports a summary, decision or procedure. A shared topic alone is insufficient.

Build a read-only preview from exact revision references. Test a dependent summary, an unrelated sibling, two independent supports, a cycle and a withdrawn correction. Show unsupported, still supported and unknown separately. Require no unrelated flags and reversible results. Never cascade edits into the archive or wiki.

### 5. Recover a procedure with its exceptions

memU and EverMemOS advertise reusable skills. Atrium already [screens claims](../../atrium/curate/claim_publishability.py) and [navigates notes](../../atrium/navigate/navigate.py). The unproven step is extracting a reusable procedure with a precondition, failed alternative, verification and stop condition.

Compare a reviewed proposal with ordinary evidence on a held-out task and a near match where the procedure must not run. Count successful checks, unsafe transfers and reviewer minutes. Reject proposals without original citations or with any unsafe transfer. Keep them outside automatic injection. Never promote third-party instructions.

## What to keep unchanged

- The [historical eight-position replay](../evaluations/2026-12-31-feedback.md) reproduced 16/23 complete sets for words, 22/23 dense and 12/23 fused. Pooling reached 23/23 with up to 24 slots. The [later ten-position baseline](../evaluations/2026-12-31-feedback-baseline.md) reports 21/23 for both hybrid and dense. Different conditions prevent a causal comparison. Preserve separate lanes.
- [Link replay](../evaluations/2026-12-30-linked-answers.md) found 7/7 destinations by default, 6/7 with reservation and 4/7 with sibling deferral. Test selective refill before hard caps. Keep the existing independent navigation and support-judgment work.
- The [earlier trials](memory-projects-2026-11.md) dropped generic recency, per-fact vectors, bilingual expansion and the entity graph. A new repository using one of these is insufficient reason to repeat it.
- Recheck this inventory when reviewing the next retrieval release. Compare changes since each linked commit across capture, correction, time, explanation, task outcomes, procedures, deletion and evaluation. Include one new system outside the backlog and one negative control per proposed change. Record rejected ideas and evidence alongside proposals.

## Repository inventory

| Repository | Evidence | Mechanism inspected or advertised | Atrium assessment |
| --- | --- | --- | --- |
| [thedotmack/claude-mem](https://github.com/thedotmack/claude-mem/blob/bab2f3f1aa5e849db508446f014442091bb27467/src/shared/semantic-context.ts) | Code | Bounded prompt-time observation injection | Overlap. Compare cost per useful observation before adding more automatic text. |
| [Gentleman-Programming/engram](https://github.com/Gentleman-Programming/engram/blob/50ac5e695e0d3a7ae87d75147ccc5240c81aa4d4/internal/store/store.go) | Code | Topic-key updates with pre-change content history | Partial. Group proposals by stable topic without overwriting evidence. |
| [arhuman/mnemos](https://github.com/arhuman/mnemos/blob/4beee364e19e58f80193cd91d494a1bafc8f7722/README.md) | Docs | Cited recall and durable project state | Overlap. Score whether cited revisions support the claim. |
| [arbazkhan971/memorx](https://github.com/arbazkhan971/memorx/blob/2e65c2c69aecb0fd9b1ce28d783eabc94b7ed53e/README.md) | Docs | Historical fact queries and a project dashboard | Partial. Test a dated decision timeline before building a UI. |
| [jholhewres/anchored](https://github.com/jholhewres/anchored/blob/465a311e98b434acff160a1d5b1f7234a5776e17/README.md) | Docs | Background merge proposals and contradiction flags | Overlap in curation. Measure reviewer effort per valid conflict. |
| [gastownhall/beads](https://github.com/gastownhall/beads/blob/1be6f10b5bcd869690f1d200e9ce961d7cc69eff/README.md) | Docs | Compaction of closed work and task links | Adjacent. Keep task ownership in the backlog and measure lost rationale. |
| [basicmachines-co/basic-memory](https://github.com/basicmachines-co/basic-memory/blob/d112c052f470d92de38e2a9f910946a8b20195c0/README.md) | Docs | Observations and wiki links, with progressive tool discovery | Partial. Test whether a small tool menu reduces failed lookups. |
| [vshulcz/deja-vu](https://github.com/vshulcz/deja-vu/blob/8cc3ec081d35b6f4fb3200ded1a51f61403526ee/README.md) | Docs | Cross-client local session indexing | Boundary. Assess coverage upstream and never read provider logs here. |
| [rtk-ai/icm](https://github.com/rtk-ai/icm/blob/b62f342ec55525efb4f09bc690adfd29e86931bc/crates/icm-core/src/feedback.rs) | Code | Searchable feedback with its own embedding text | Gap. Try finding similar reviewed mistakes without embedding raw feedback. |
| [huggingface/funes](https://github.com/huggingface/funes/blob/5cdc424236a2ff02ee2d469892e3f3d65f7f4e95/README.md) | Docs | Publishable session memory dataset | Boundary. Reproduce locally with frozen manifests and no corpus upload. |
| [mnemon-dev/mnemon](https://github.com/mnemon-dev/mnemon/blob/a0dd75ae17781e9e05f3c7c147b9b868b5c2a773/internal/memory/graph/causal.go) | Code | Causal language patterns and overlap thresholds | Gap. Test cited rationale chains with Spanish negatives before trusting edges. |
| [topoteretes/cognee](https://github.com/topoteretes/cognee/blob/847de5bcbb5371ed49cb460c3308b83f1a28ba8a/cognee/memify_pipelines/apply_feedback_weights.py) | Code | Session feedback pipeline updates graph weights | Defer. Replay offline and measure damage to valid minority evidence. |
| [supermemoryai/supermemory](https://github.com/supermemoryai/supermemory/blob/d6ca462209f0f00da12966e4edb322c4ba95d4c6/README.md) | Docs | Profiles with updates and expiry advertised | Partial. Test expiry of reviewed preferences within one project. |
| [MemTensor/MemOS](https://github.com/MemTensor/MemOS/blob/6c63b6eb8c0345c3075d00014899736b527d9073/apps/memos-local-plugin/core/feedback/evidence.ts) | Code | Local plugin gathers bounded evidence for a decision repair | Partial. Show reviewers both supporting and contrary evidence for a flagged passage. |
| [NevaMind-AI/memU](https://github.com/NevaMind-AI/memU/blob/2332c5639223717e6ff2f2beffe372db37489336/README.md) | Docs | Reusable Markdown skills extracted from successful workflows | Gap. Test review-only procedure proposals with explicit failure conditions. |
| [agiresearch/A-mem](https://github.com/agiresearch/A-mem/blob/ceffb860f0712bbae97b184d440df62bc910ca8d/agentic_memory/memory_system.py) | Code | Prompts for evolving relationships between notes | Partial. Preview affected claims when a correction is proposed. |
| [os-space/OpenMemory](https://github.com/os-space/OpenMemory/blob/487f19ed7cdd88cb7ee845f9acde7318f53c871d/README.md) | Docs | Multiple memory sectors | Trial only. Compare intent routing with separate dense and lexical controls. |
| [memodb-io/memobase](https://github.com/memodb-io/memobase/blob/358c16bbc6d687937d79bc2f984a11c3be8da901/readme.md) | Docs | User profile as a separate memory product | Partial. Test preference scope and exceptions across projects. |
| [campfirein/byterover-cli](https://github.com/campfirein/byterover-cli/blob/1052ac1a5dd0fde4da8693d4712064f7876c269c/README.md) | Docs | Curated context tree shared across tools | Overlap. Measure the navigation cost of one additional level. |
| [OSU-NLP-Group/HippoRAG](https://github.com/OSU-NLP-Group/HippoRAG/blob/d5c8329422e0a0b834a15874545cb6a74b4f9b26/src/hipporag/HippoRAG.py) | Code | Index identity manifest validation | Overlap. Include model and index identity in replay results. |
| [HKUDS/LightRAG](https://github.com/HKUDS/LightRAG/blob/df498b73c5f8717f5ec8dcc4adbc1c680a918d17/lightrag/operate.py) | Code | Source identifiers merged during graph processing | Partial. Preserve individual revisions when testing derived dependencies. |
| [qhjqhj00/MemoRAG](https://github.com/qhjqhj00/MemoRAG/blob/7c23dfa855289a2a99fe72c98e024105196ce01e/memorag/memorag.py) | Code | Memory model rewrites queries into surrogate queries | Trial only. Measure new evidence against false premises and added latency. |
| [Markgatcha/memos](https://github.com/Markgatcha/memos/blob/a2e30a68004fa5746297387bbee82e3f1966f558/src/feedback.ts) | Code | Task outcomes split by actual memory use, with observational uplift | Partial. Pair explicit use with independently checked outcomes offline. |
| [mem0ai/mem0](https://github.com/mem0ai/mem0/blob/01e71093f862b7a76d83384433f7be3a955da06e/mem0/memory/main.py) | Code | Entity boosts at search time | Trial only. Test rare aliases against exact identifiers and ambiguous names. |
| [getzep/graphiti](https://github.com/getzep/graphiti/blob/f406e9281278a8ee75cdd4b59c73b07d2ec9484a/graphiti_core/utils/maintenance/edge_operations.py) | Code | Separate edge validity and expiry metadata | Partial. Distinguish effective time from the time a correction became known. |
| [hindsightai/hindsight](https://github.com/hindsightai/hindsight/blob/37c5a45dd2dcba511d8e00ac9e5bf76522b60e58/hindsight-api-slim/hindsight_api/engine/search/retrieval.py) | Code | Caller window can bypass date inference in temporal retrieval | Partial. A strict cutoff must cover every lane and link. |
| [letta-ai/letta](https://github.com/letta-ai/letta/blob/8816d3a8516893bfdc0fa14bfb1235226012e295/README.md) | Docs | Letta points to Letta Code as the active implementation | Redirect. Count one design family here. |
| [letta-ai/letta-code](https://github.com/letta-ai/letta-code/blob/9b1781f95d83f7e2a63607a1af7647106e50e663/src/memory-constraints.ts) | Code | Limits on core memory and individual files | Partial. Charge recurring index text to the full session budget. |
| [zilliztech/memsearch](https://github.com/zilliztech/memsearch/blob/daffc55662604d079316606b7edf932f9c32555c/plugins/claude-code/hooks/user-prompt-submit.sh) | Code | Prompt hint leaves expansion to a separate recall skill | Partial. Compare one optional read with eager link expansion. |
| [volcengine/OpenViking](https://github.com/volcengine/OpenViking/blob/241b1bab9f4ffe196de1a7d8745a42663260ef4e/openviking/retrieve/rerank_scoring.py) | Code | Per-document rerank flag and fallback scores | Overlap. Preserve the distinction in diagnostics. |
| [zjunlp/LightMem](https://github.com/zjunlp/LightMem/blob/80211869f55e9c2276a7e7f564356d6cb03b7d8c/README.md) | Docs | Flat facts or event-based extraction | Trial only. Compare events with current synthesis on multi-step answers. |
| [VectifyAI/PageIndex](https://github.com/VectifyAI/PageIndex/blob/75804be856f44098d955f677d2b6ac83e8a5a4dd/README.md) | Docs | Reasoning over document trees | Overlap. Validate existing navigation on independent questions first. |
| [chroma-core/chroma](https://github.com/chroma-core/chroma/blob/de23e66316caa9edbc571427c9d9e617a8abf458/rust/worker/src/execution/operators/ranked_group_by.rs) | Code | Ranked results per group | Trial only. Hard caps can lose two required excerpts from one source. |
| [qdrant/qdrant](https://github.com/qdrant/qdrant/blob/59dc45d1027ff33546093a6448b28a53d719544b/lib/shard/src/grouping/driver.rs) | Code | Refill requests for incomplete groups | Trial only. Refill once when independent evidence is missing and time remains. |
| [langchain-ai/langmem](https://github.com/langchain-ai/langmem/blob/fe6d15e70d8bb0747683be4ac251f7841d8fafad/src/langmem/knowledge/extraction.py) | Code | Extraction with independent update and delete controls | Boundary. Restrict changes to review proposals. |
| [mastra-ai/mastra](https://github.com/mastra-ai/mastra/blob/ed5230429825a46a40b66995c11ded2e5a1d4799/packages/memory/src/processors/observational-memory/observational-memory.ts) | Code | Buffered observations and token thresholds | Partial. Measure continuity across long tasks against summary lag. |
| [MemMachine/MemMachine](https://github.com/MemMachine/MemMachine/blob/3f8533a84b57d0724101d1bd1d27c30ea2ebed16/README.md) | Docs | Separate episodic and profile stores | Overlap in purpose. Keep curated facts separate from episodes. |
| [EverMind-AI/EverMemOS](https://github.com/EverMind-AI/EverMemOS/blob/1b239e7a3dcef5b9286c34216097bb3610f6a1b9/README.md) | Docs | Separate user episodes and agent skills | Partial. Keep personal facts out of reusable procedures. |
| [memvid/memvid](https://github.com/memvid/memvid/blob/e6bd9f7b9c38cd8d5370fa0fc936ac1dcd751813/README.md) | Docs | Timeline inspection and rewindable memory | Partial. A current index alone cannot reproduce a past answer. |
| [MemoriLabs/Memori](https://github.com/MemoriLabs/Memori/blob/574b1ea3e876f100ef82c37817d603eb7e258e59/README.md) | Docs | Structured capture of conversation and execution | Boundary. Derive action evidence only from the canonical archive. |
| [modelcontextprotocol/servers](https://github.com/modelcontextprotocol/servers/blob/aeb33c4a7f9761f1428760579209344cbb7cb997/src/memory/index.ts) | Code | Explicit entity observations and relations | Adjacent. Prefer reviewed relations over another broad graph. |

## Verification

Run from the Atrium repository root. The first command replays public rows. The second checks local behavior. Neither runs competitors.

```sh
uv run --extra server python -m benchmarks.feedback.regression
uv run --extra server pytest -q tests/test_feedback_*.py tests/test_hosted_feedback.py tests/test_temporal_assertions.py tests/test_history_reservation.py tests/test_context_policy.py tests/test_navigate*.py
```

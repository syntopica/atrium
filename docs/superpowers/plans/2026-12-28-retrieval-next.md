# Continue Atrium retrieval and temporal memory

## Scope

Work autonomously in the existing Atrium checkout. Report progress and the final executive summary in Spanish. Improve retrieval on independent real projects, especially when the cross-encoder runs out of time. Implement and publish justified fixes, including regressions and before/after measurements. Keep experiments isolated until the evidence supports adoption. Continue independent work through blockers. Do not repeat the audit.

## Starting state

Read the repository guidance and retrieve project history with `atrium_context` scoped to the checkout. Review Tadu once and use task titles in reports. Read these records in order.

1. [Reliability fixes and measured limits](../../evaluations/2026-12-28-retrieval-reliability.md) and [monitoring](../../monitoring.md#diagnose-incomplete-retrieval).
2. [Blind study](../../evaluations/2026-12-28-retrieval-validation.md), [temporal review](../../evaluations/2026-12-28-temporal.md) and [system comparison](../../evaluations/2026-12-28-retrieval-landscape.md).
3. [Original audit](../../reviews/2026-12-28-memory-audit.md), [quality plan](2026-12-28-memory-quality.md), [earlier policies](../../evaluations/2026-12-28-context-policies.md) and [benchmark guide](../../../benchmarks/memory_compare/README.md).

The original audit ended at Atrium `1141c59` and Scribe `0df2224`. Atrium `1fbba81` added a bilingual study, offline temporal checks and experimental reservation. The commit adding this prompt includes deadline, diagnostic and dense retrieval fixes. Identify it with `git log -1 --diff-filter=A --format=%H -- docs/superpowers/plans/2026-12-28-retrieval-next.md`. Check current heads before relying on any of these snapshots.

## Branch and publication

Use only the existing main branch. Preserve unrelated work. Check installed CLI versions and relevant help before running commands. From the Atrium root, verify both repositories and inspect pending work.

```sh
for repo in . ../scribe; do
  git -C "$repo" status --short --branch
  git -C "$repo" rev-parse HEAD
  git -C "$repo" ls-remote origin refs/heads/main
done
tadu prime .
```

Scribe is a read-only reference unless work there is specifically authorized. Do not deploy, refresh production, change archives, write curated knowledge, read provider transcripts or edit historical reports. Use disposable isolated stores and the supported read-only interface for local diagnostics. Keep questions, record bodies, private identifiers and model inputs out of published files and external services. Use synthetic data for service tests.

## Running work

No previous job needs resuming. Check host load and storage before running new comparisons. Cap CPU and memory. Keep one task directory for disposable data. Verify recovery points before creating copies. Retain the private benchmark selectors and questions needed to reproduce earlier evidence.

## Checks

Verify the current baseline first. Use the same environment for the candidate. Run the exact focused tests in the reliability report, the following checks and any additional applicable repository gates. For the SQL gate, check whether planning ran against a schema. Use a disposable schema if necessary and preserve existing links.

```sh
uv run --extra server pytest -q --tb=short
uv run --extra server codeality-py gate
pnpm dlx @syntopica/db-quality@0.6.0 gate
tadu doctor .
git diff --check
```

## Next steps

1. **Plan and challenge the design.** Use Superpowers planning, parallel independent agents, test-first fixes, independent review and verification. Use CodeGraph first for structural navigation. Ask Claude to critique a generic plan through `ask-claude` with tools disabled, using only the owner's designated subscription. Verify profile selection first. Do not send project material, corpus data, paths or private summaries. If it is unavailable, record that and continue independent work. Check Tadu for existing items on cross-encoder coverage, abstention, hub links and blind evaluation. Claim relevant items and keep their evidence current.
2. **Freeze independent evidence.** Split calibration and final validation by project, time and near-duplicate family before scoring. Aim for at least 200 new balanced Spanish and English questions across several projects, with enough hard negatives to estimate false positives. Include exact, semantic, ambiguous, time-specific, corrected, contradictory, unanswered, link-only and multi-source cases. Define sufficient alternative source sets, validity intervals and corpus scope for negatives. Compare normalized questions, source revisions and paraphrases against available prior splits. Quarantine uncertain overlap. Have independent authors and blind judges work locally without seeing system identity, rank or policy. Pool every backend's results, add known positives and adjudicate disagreements. Freeze digests before opening results. If the private inputs cannot be evaluated locally, use permitted project sources, name the limitation and withhold claims about private conversations.
3. **Measure the bottleneck.** Profile queue, embedding, scoped dense ranking, lexical retrieval, tokenization, inference, link expansion and serialization. Alternate matched control and candidate runs on the same host and snapshot. Include cold and warm runs, realistic long records, queue contention, no candidates, exhausted budgets and failures. Compare one pair per call with small bounded batches under the same wall deadline. Retain completed scores, exact provenance, FIFO fairness and client fallback. Test what happens when the final native call overruns. Reject changes that improve average coverage by sacrificing tail latency or supported answers.
4. **Calibrate relevance.** On calibration projects only, compare the default, history reservation, bounded sibling expansion and confidence rules. Keep incomplete evidence distinct from a supported abstention. Report full and interrupted reranking separately. Include controls for semantic paraphrases and the only useful link at the last slot. Freeze thresholds and acceptance criteria before evaluating the reserved projects once.
5. **Validate time and provenance.** Bind each claim to its source revision, exact span, observation time, effective interval and explicit correction edges. Test equal timestamps, reverts, temporary exceptions, unresolved conflicts and deduplication across sources. Compare current and as-of queries. Keep derived state rebuildable. Never use recency alone to resolve a contradiction or permanently remove evidence.
6. **Compare fairly and decide.** Refresh changed upstream claims against official docs, source and recent studies. Compare available local implementations of Mem0, Chroma, Graphiti/Zep, Letta and Hindsight under equivalent retrieval conditions. Separate extraction, generation, graph construction, indexing and search costs. Record exclusions. Keep infrastructure changes out unless paired results justify them.
7. **Deliver.** Report Hit@8, MRR, multi-source completeness, false positives, missed answers, abstentions, inconclusive outcomes, CPU, peak RSS, evidence bytes and characters, named tokenizer counts, p50 and p95. Break down by language, project, query class and scored fraction. Include paired gains and losses with uncertainty. Have a separate reviewer check regressions, privacy and methodology. Write new dated reports, update Tadu, run all gates and commit only verified paths. Push to main and compare `git rev-parse HEAD` with `git ls-remote origin refs/heads/main`. Remove only confirmed disposable task artifacts. End with a Spanish executive summary, verification commands, measured tradeoffs and the smallest remaining steps.

## Known pitfalls

The 28-question inventory and all older studies are regression material. Earlier 85/88 label files were missing on the previous host. Never treat missing files as proof of independence. A zero score cutoff lost nine supported answers on complete ranking. Reserving one history slot rescued a single repeated case. Both local probes hit the reranking deadline on 28 of 28 queries. The follow-up scored 379 of 1,792 records. Its dense stage improved in isolation while total observed latency increased. Use fresh paired measurements before claiming a speedup or enabling a ranking policy.

## Checkpoint after the paired CPU replay

- [x] Reject a fixed batch of two on mixed short excerpts. See the [paired report](../../evaluations/2026-12-28-paired.md). Keep single-pair inference and the current threshold.
- [x] Add an offline digest for declared study boundaries and test invalid temporal correction targets, simultaneous reversals and temporary conflicts.
- [ ] Recover the two historical exclusions on their owning host. Have independent authors prepare the new projects, audit the declared time ranges and freeze the inventory before calibration. The preflight does not certify independence.
- [ ] Profile the full request path with long records and contention. Keep public comparisons and policy adoption pending blind judgments.

## Checkpoint after hosted load and question review

- [x] Measure the [loopback server under contention](../../evaluations/2026-12-28-hosted-load.md). Keep the current server settings. The separate four-thread replay still delivered zero scores for the longest waiter in every burst. Test an offline queue-aware budget against FIFO before considering a change.
- [x] Freeze [200 bilingual questions and two independent line reviews](../../evaluations/2026-12-28-reservation.md) locally. The ignored study folder is .benchmarks/reserved-2026-12-28. Verify its manifest and review hashes before use.
- [ ] Obtain both historical inventories from their owning host. Check the reserved questions and source families against them. Finalize complete support sets and passage boundaries before calibration. Keep the validation questions sealed until criteria are fixed.

## Checkpoint after queue sharing

- [x] Compare FIFO with [offline time sharing](../../evaluations/2026-12-28-queue.md) in both languages. Keep production unchanged. Sharing avoided timeouts but reduced first-turn scoring depth and worsened third-position p95.
- [x] Simulate protecting the first 16, 20 and 24 scores across 27 cost triples. Protecting 20 rescues the rank-20 example but misses other placements.
- [ ] Replay protected depth on the isolated server with variable costs and difficult, rank-controlled passages. Measure earlier losses and later gains under the same arrival schedule. The reserved project inventory remains sealed pending historical checks.

## Checkpoint after the protected-depth trial

- [x] Replay [protected depth on the isolated server](../../evaluations/2026-12-29-protected-depth.md) with 36 matched blocks. Protecting 20 lost twelve supported answers and gained seven. Reject it and keep FIFO.
- [x] Check the reserved questions against both historical inventories. See the [addendum](../../evaluations/2026-12-28-reservation.md#addendum-2026-12-29-both-historical-inventories-checked). No repeat or paraphrase was found. Revision ancestry of conversation answers remains unreviewed.
- [x] Fix support sets and passage boundaries on the two calibration projects, then record the initial rank of support there. Two reviewers who had not read the validation questions agreed on all 100. See the [support and abstention report](../../evaluations/2026-12-29-support-and-abstention.md). No score cutoff separates unanswerable questions, so the floor stays.
- [x] Check whether a shorter pair is viable. It is not: at 128 tokens the decisive line is fully visible in 27 of 79 calibration questions, against 58 today. See the [window report](../../evaluations/2026-12-29-focused-window.md).
- [x] Repeat the question-focused window on conversation passages under the real deadline. It lowered 22 ranks and raised 6, so it is rejected. See the [conversation report](../../evaluations/2026-12-29-window-conversations.md).
- [x] Test fewer candidates. On 173 earlier questions, 32 passages in total found as many answers as all 64 for half the time. Those questions tuned the reranker, so this is a candidate and not a decision.
- [x] Look for a second abstention signal in the same scores. None separates unanswerable questions, so no validation run was made. See the [support and abstention report](../../evaluations/2026-12-29-support-and-abstention.md#other-signals-from-the-same-scores).
- [x] Compare 32 passages with 64 on conversation questions that never tuned the reranker. Accept it only if it loses no answer that 64 finds. It lost eight and gained one, so 64 stays. See the [scoped candidates report](../../evaluations/2026-12-30-scoped-candidates.md).
- [x] Ask the conversation questions inside their project. The answer reaches the candidates in 204 of 302 instead of 133. Same report.
- [x] Measure two hosted questions at once against one after the other. Sharing the four cores only delays the first, so the lock stays. Same report.
- [x] Try other fusion weights and fewer passages per conversation. More answers reach the candidates, fewer reach the final eight, so nothing changes. Same report.

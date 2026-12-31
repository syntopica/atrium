# Seven offline memory experiments and a repository refresh

Keep the deployed ranking and link expansion unchanged. The strongest reason is the contrast between the frozen questions and the linked-only control. Reducing context saved tokens in the first and lost every destination in the second.

## 1. Candidate selection and refill

The [replay](../../benchmarks/capabilities/replay.py) verified the frozen manifests and reconstructed all 42 excerpts from Git. It used the [28 previously judged questions](2026-12-28-retrieval-validation.md) locally. This is a regression set. The author of these policies already knew the results of prior studies.

All passages enter one flat SQLite pool as notes. Each gets the same raw excerpt for word and vector search, without synthetic dates or appended wiki links. The dense arm uses the cached CPU model, asymmetric prefixes and exact dot products. The fused arm uses Atrium's weighted reciprocal ranks. There is no cross-encoder, per-population split or automatic link insertion here. This measures selection in a small inventory. It cannot be compared directly to the hosted service.

| First eight | All required /23 | Both required /11 | Losses vs fusion | Nonempty negatives /5 | Local p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Words | 17 | 9 | 6 | 3 | 3.11 |
| Dense | 21 | 9 | 2 | 5 | 82.87 |
| Fused | 23 | 11 | 0 | 5 | 85.96 |
| One per source | 23 | 11 | 0 | 5 | 85.97 |
| Cap with one extra page | 23 | 11 | 0 | 5 | 85.96 |
| One-place boost for project-specific terms | 23 | 11 | 0 | 5 | 86.62 |
| Identifier syntax routes to words, otherwise dense | 22 | 10 | 1 | 5 | 82.54 |

All arms recorded zero lexical interruptions and zero observations over three seconds. Timing includes warm query inference where used. Arms share computed orders. Refill scans at most eight more precomputed positions and incurs no remote call. Time differences between arms are descriptive only. There are 41 distinct source selectors, no required pair sharing a selector and no headroom above 23. The [additional controls](../../tests/test_capability_replay.py) show that refill can recover another source but cannot restore a second necessary passage from a capped source. Shared aliases do not receive the boost. Reject unconditional grouping and identifier routing.

## 2. Automatic expansion versus one follow-up

Use the first five fused passages as roots. Compare their first three unique direct links with two menus of 48-character hints. Each menu reads one target using its position in the full fused order. The small menu offers three targets, the full menu offers all. The counts include every rendered hint and passage using the local embedding tokenizer. They exclude transport, JSON envelopes, model deliberation and replies. The cost unit is a required passage found per thousand rendered tokens. Reads are simulated in memory. An unhelpful read returned no new required passage.

| Arm | Required hits | Complete /23 | Tokens | Hits per 1k | Unhelpful reads / reads | Local p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Roots | 33 | 22 | 8,382 | 3.94 | 0/0 | 86.83 |
| Eager | 33 | 22 | 12,597 | 2.62 | 0/0 | 86.48 |
| Small menu | 33 | 22 | 11,368 | 2.90 | 26/26 | 86.24 |
| Full menu | 33 | 22 | 13,697 | 2.41 | 26/26 | 86.36 |

All four already cover the four linked questions from their roots. In a separate seven-turn [stress fixture](../../benchmarks/capabilities/link_stress.py), only a link contains the answer. The secondary order deliberately puts the requested destination first among the links, an optimistic upper bound. Roots recovered 0/7 for 168 tokens, eager 3/7 for 672, the small menu 3/7 for 644 with four wrong reads, and the full menu 7/7 for 980. No transport failed in this in-memory experiment.

For an interruption control, filter the [archived CSV](2026-12-28-retrieval-validation.csv) on replay, auto and control. With one pair scored, all 28 reranks were incomplete and 17/23 sets were complete. With 42 pairs scored, none were interrupted and 21/23 sets were complete. Those rows have different candidate construction and cannot establish the relative cost of these menus. Keep a linked-only control in any future comparison.

## Constructed controls

These are adversarial fixtures with known answers. No autonomous extraction, human review time or improvement on new real tasks was measured. Self-check times below are approximate elapsed time between inspecting the fixture and verifying the expected decisions, including command overhead.

### 3. Procedure transfer

[Proposal](../../benchmarks/capabilities/proposal.py) requires reviewed original observations, exact admitted spans, a shared scope and verification rule, one success and one failed alternative. It refuses third-party observations and conflicts. The CSV fixture derives two citations from actual parser outcomes. On a previously unused row containing a quoted delimiter the last attempted separator failed while the reviewed choice succeeded. A different dialect and an unrelated project both stopped. Two source checks took about 0.10 minutes of agent self-review. The last attempt is a weak baseline. No command was learned or executed from recalled text.

### 4. Preference scope

An English and a Spanish label map to the same manually defined topic. Each exercises a local override, another project and the exact expiry instant. The last episode gave four incorrect choices in six attempts. [Scoped selection](../../benchmarks/capabilities/preference.py) gave zero. It refuses ambiguous applicable overrides. This tests deterministic admission after topic resolution, not multilingual intent recognition.

### 5. Event buffering

The [timeline](../../benchmarks/capabilities/event_trial.py) holds 24 dated-by-turn decisions with exact source revisions and reasons. The current synthesis text renderer joins supplied output. Publishing each item immediately made 24/24 available on its turn. Batches of four made 6/24 available with up to three turns of lag. Closing once made 1/24 available with up to 23 turns of lag. Full fact lists retained all reasons and exposed 24 items for review. Keeping only the newest complete sentences within a 60-word summary retained six reasons and lost 18. The deliberately lossy policy discards the facts field. This is a bound on compaction, not an observed loss by the production synthesizer. Compare against independently reviewed current summaries before deployment.

### 6. Reviewed mistakes

Three matching examples and one conflicting project exception compete in the [mistake fixture](../../benchmarks/capabilities/mistake_trial.py). Topic-only grouping abstained on all three follow-ups. Majority weighting produced two false matches, including the minority exception. Requiring the matching project retained both supported actions, rejected the unseen project and reduced candidate inspections from 12 to four. Rechecking the nine decisions took about 0.12 minutes of agent self-review. The fixture contains no raw judgments. Do not feed global helpfulness into ranking.

### 7. Two-step rationale

[Four bilingual cases](../../benchmarks/capabilities/causal_trial.py) include two unsupported premises. Word overlap completed 0/2 positive chains with four unsupported outputs. A supplied surrogate query excluding the first hit completed 2/2 with four extra reads but answered both false premises. An exact premise check with reviewed causal links completed 2/2 with two extra reads and zero unsupported outputs. One local run spent 0.0374, 0.0424 and 0.0218 ms respectively across four cases. These tiny timings exclude query generation. The cited arm combines a premise check and explicit edges, so the trial cannot isolate their effects.

## Refresh of the repository inventory

Compared the default branch tips with the [41 pins](../studies/2026-12-31-memory-capabilities.md). Thirty-seven were unchanged at inspection. The following four comparisons cover 43 commits. This is a review of public change descriptions and file lists.

- [claude-mem](https://github.com/thedotmack/claude-mem/compare/bab2f3f1aa5e849db508446f014442091bb27467...c7b61630ab86f60651bb9a39be67b61f19281461) changed budget fitting, association of queued recall with its originating message and output handling. Preserve request identity and test short evidence after a discarded long item. Do not import provider readers.
- [engram](https://github.com/Gentleman-Programming/engram/compare/50ac5e695e0d3a7ae87d75147ccc5240c81aa4d4...038e79d1005c962b234f605ca27055f414936216) changed session-start project loading and added hooks. Removing automatic loading would risk the linked-only cases above.
- [deja-vu](https://github.com/vshulcz/deja-vu/compare/8cc3ec081d35b6f4fb3200ded1a51f61403526ee...170a4a562c2787d8cebf9b2eeb6e2e6e6fd14adb) changed capture classification and indexing. Treat provider discovery as an archive concern.
- [OpenViking](https://github.com/volcengine/OpenViking/compare/241b1bab9f4ffe196de1a7d8745a42663260ef4e...93bbe66cc6a80d328bb11d4a1a65404cc177cfa4) changed agent reply settings and documentation. No evidence warrants a retrieval change.
- New comparator [LangGraph checkpoint base](https://github.com/langchain-ai/langgraph/blob/72319860b86fce92239489bb278d7f775cb6d9af/libs/checkpoint/langgraph/checkpoint/base/__init__.py#L647-L697) follows parent checkpoints and ordered writes. A parent-linked manifest could distinguish replay branches. Reject copying mutable agent state into the disposable index. A branch reconstructed without original evidence cannot support an historical claim.

## Reproduction

Run from the repository root. The final command requires the original private manifests, adjacent pinned Git sources and cached model. Only aggregate outputs should leave the machine.

```sh
uv run --extra server pytest -n0 -q tests/test_capability_controls.py tests/test_capability_replay.py
uv run --extra server python -m benchmarks.capabilities.controls
HF_HUB_OFFLINE=1 ATRIUM_THREADS=4 uv run --extra server python -m benchmarks.capabilities.replay .benchmarks/retrieval-2026-12-28
```

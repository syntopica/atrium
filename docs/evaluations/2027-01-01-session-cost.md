# How much evidence survives a session reset?

**Keep sending full passages by default.** Replacing every repeated excerpt with a reference reduced newly emitted evidence tokens by 66.5% in this replay. After a reset only 12 of 23 answerable turns still carried all their required passages. Keeping six of eight results intact looked safer on these questions but failed a control where the eighth passage was essential.

## Replay design

The [Letta Code comparison](../studies/2026-12-31-memory-capabilities.md#repository-inventory) raised the recurring cost of memory. Reuse the [frozen inventory and fusion settings](2026-12-31-capability-trials.md) without changing retrieval. The 28 questions form two **simulated** sessions of 14 turns each by project, in input order. They are regression cases, not independent conversations. All 42 excerpts come from the digest-verified local inventory. The first eight fused results are identical across policies.

A reference such as `See 2.4` means the fourth passage on the second turn of this project. A reference is emitted only when shorter than the full text and an exact match on project, passage ID, frozen source selector and text was sent in full within the window. References never extend the window. No label informs selection.

| Window in turns | Full passages | References | New tokens | Cumulative tokens | All history /23 | Previous turn only /23 | Reset /23 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 224 | 0 | 13,200 | 99,671 | 23 | 23 | 23 |
| 1 | 189 | 35 | 11,127 | 84,800 | 23 | 23 | 18 |
| 3 | 144 | 80 | 8,592 | 67,248 | 23 | 19 | 16 |
| 14 | 71 | 153 | 4,423 | 45,813 | 23 | 14 | 12 |

New tokens sum the locally cached embedding tokenizer's count for each passage or reference. Cumulative tokens count all earlier outputs again on every subsequent turn of that project, including the current output. This models full retransmission. Both exclude separators, client metadata, instructions, prompts, model output and caching discounts. Neither estimates billed usage.

Coverage counts only required passages returned for that query and resolvable under each retention assumption. Previous turn only allows full text from the current and preceding turn. Reset allows just the current turn. The reader is assumed to resolve available references perfectly. All five negative questions still returned results. No policy tested answer correctness.

## Protecting the leading results

Hold the window at 14 and always send the first K passages in full. Repeat the same experiment under 100 shared question permutations with seed 317, retaining project boundaries. Each range is the observed minimum and maximum across permutations.

| K | New tokens in original order | Reset /23 | Reset range /23 | New token range |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 4,423 | 12 | 5–13 | 4,420–4,428 |
| 1 | 5,205 | 16 | 12–19 | 5,080–5,472 |
| 2 | 6,287 | 19 | 16–22 | 6,006–6,548 |
| 3 | 7,395 | 21 | 20–23 | 7,096–7,849 |
| 4 | 8,546 | 22 | 21–23 | 8,223–8,967 |
| 5 | 9,822 | 22 | 22–23 | 9,557–10,220 |
| 6 | 10,902 | 23 | 23–23 | 10,719–11,343 |
| 7 | 11,886 | 23 | 23–23 | 11,826–12,252 |
| 8 | 13,200 | 23 | 23–23 | 13,200–13,200 |

Permutations change earlier exposure, never a passage's rank for a given question. The [eighth-position control](../../tests/test_session_cost.py) exposes the limitation of choosing K from this sample. A live client would need verified retention and full-text fallback on a miss before offering this optimization.

## Reproduce

Run from the checkout with the private fixture and model already present. The benchmark emits aggregates only, builds the index in memory and rejects interrupted lexical retrieval.

```sh
HF_HUB_OFFLINE=1 ATRIUM_THREADS=4 uv run --extra server python -m benchmarks.capabilities.session_replay .benchmarks/retrieval-2026-12-28
uv run --extra server pytest -n0 -q tests/test_session_cost.py tests/test_capability_replay.py tests/test_capability_controls.py
```

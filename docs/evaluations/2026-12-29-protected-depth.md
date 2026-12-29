# Protecting twenty scores still loses supported answers

Keep the existing FIFO server unchanged. Protecting the first twenty scores of a request that finds the worker free recovered the rank 16 to 20 answers that immediate sharing lost there. It then lost six second-turn answers and six first-turn answers that started below rank 20. Both sharing policies fail the rule set before the trial, which rejects any candidate that loses supported answers.

## Paired observations

The [anonymous journal](2026-12-29-protected-depth.csv) has 99 requests per arm in 36 blocks, using 57 distinct questions. A hit means the only supporting record is among the eight returned.

| Measure | Current FIFO | Share at once | Protect 20 |
| --- | ---: | ---: | ---: |
| Hits at eight | 66 | 59 | 61 |
| Mean reciprocal rank at eight | 0.480 | 0.464 | 0.466 |
| Requests without a delivered score | 27 | 0 | 0 |
| Client timeouts | 1 | 0 | 0 |
| All 32 candidates scored | 30 | 2 | 3 |
| Candidates scored | 1,722 | 1,669 | 1,659 |
| Wall p50 / p95, seconds | 4.55 / 4.83 | 3.23 / 4.64 | 3.42 / 4.63 |
| CPU seconds, client and server process | 588.9 | 577.5 | 572.9 |

Peak RSS was 2.13 GiB for the shared process. It cannot be split by arm.

| Paired change | Gains | Losses | Net | 95% range |
| --- | ---: | ---: | ---: | ---: |
| FIFO to sharing | 8 | 15 | −7 | −13 to 0 |
| FIFO to protecting 20 | 7 | 12 | −5 | −12 to 2 |
| Sharing to protecting 20 | 6 | 4 | +2 | −3 to 7 |

The ranges are descriptive. They resample whole blocks 5,000 times with Python Random(703). Both comparisons with FIFO include zero, so the net change is uncertain. The individual losses are observed.

## Where answers move

| Position in the queue | Requests | Hits, FIFO / share / protect 20 | p95 seconds, same order |
| --- | ---: | ---: | ---: |
| First | 36 | 34 / 22 / 28 | 3.42 / 2.46 / 3.33 |
| Second | 36 | 26 / 25 / 21 | 4.67 / 4.59 / 4.60 |
| Third | 27 | 6 / 12 / 12 | 4.99 / 4.68 / 4.67 |

| Rank of the support before reranking | Requests | Hits, FIFO / share / protect 20 |
| --- | ---: | ---: |
| 1 to 8 | 25 | 24 / 25 / 25 |
| 9 to 15 | 24 | 18 / 23 / 23 |
| 16 to 20 | 25 | 16 / 7 / 10 |
| 21 to 32 | 25 | 8 / 4 / 3 |

All twelve losses under protection had support below rank 15. Six were first turns at ranks 21 to 32. The other six were second turns at ranks 16 to 20, which had less time left. The gains came mostly from third turns at ranks 9 to 15, where FIFO never scored anything.

Protection does not guarantee twenty scores. Three of 36 first turns stopped at 14, 18 and 19 because the original three-second cap still applies. One of those had its support at rank 20. FIFO also missed that answer.

Only a few requests fell exactly on the ranks of interest. In the first position, protection kept both rank 20 answers that FIFO found. It also kept both rank 21 answers, because those turns had time for 23 and 32 scores. The deterministic rank 21 test shows the loss when scoring stops at 20.

## The mix of ranks changes the balance

The trial deliberately oversampled buried support. Without contention, 128 questions gave 114 with support that a full rerank puts in the top eight. Of those, 82 started at ranks 1 to 8, 17 at 9 to 15, 5 at 16 to 20 and 10 at 21 to 32. Weighting the hit rates by that mix gives 0.859 for FIFO, 0.889 for sharing and 0.890 for protection.

So sharing might help on average when support usually starts high. This weighting was added after seeing the results, and the mix comes from invented records. It is a reason to measure the initial ranks of real questions, not a reason to adopt the policy.

## Protocol and limits

The code under test is revision 95c2152 plus the `protected` option in [the offline adapter](../../benchmarks/memory_compare/queue_reranker.py). No production code imports it. An isolated EngineServer used four inference threads, one tokenizer thread and offline cached CPU models. The project held 64 invented incident records of 148 to 1,965 characters, built from eight symptoms and eight causes. One record supports each question. Questions paraphrase the records in English and Spanish, and the other records act as near misses.

An unbounded run first recorded the initial rank of every support. Blocks then drew questions from four rank bands, rotated over queue positions. Every fourth block had two simultaneous dense requests and the rest had three. All arms ran each block with the same questions and submission order, and the arm order rotated over its six permutations. The harness checked the initial rank again whenever a request returned. Client budgets were five seconds, with the usual three-second rerank cap and half-second margin.

The trial has no automatic requests, spaced arrivals or isolated controls. The earlier [queue report](2026-12-28-queue.md) covers those shapes on easier questions. The host was shared and its load average was 18 to 27 when the trial ended. A pair cost between 56 and 225 ms, with a median of 86. Only questions that a full rerank answers were eligible. The records are short and synthetic, and say nothing about private conversations.

## Decision

Stop tuning how the queue divides time. At about 86 ms per pair, three simultaneous dense requests cannot all score 32 candidates in 4.5 seconds. Every policy tested only chooses who misses. The next candidate should lower the cost of a pair or the number of pairs, and should first record the initial rank of support on the calibration projects.

```sh
uv run --extra server pytest -n0 -q tests/test_queue_budget.py tests/test_queue_reranker.py tests/test_hosted_deadline.py tests/test_partial_rerank.py
```

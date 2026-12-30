# Questions inside their project, 32 passages against 64, and two at once (2026-12-30)

Keep reranking all 64 passages. On questions that never tuned the reranker, 32
lost eight answers that 64 finds and gained one. The rule set
before the run was to lose none. No question, title or identifier is published.

## Asking with the project brings half of the missing answers back

The [earlier note](2026-12-30-answer-reach.md) measured one lane. This run is
the real candidate step, before reranking, on the live index with the workspace
of the answer as the project. 30 questions of the first set are left out: no
record of their answer carries a workspace.

| Answer among the candidates | First set (143) | Second set (159) | Both (302) |
| --------------------------- | --------------: | ---------------: | ---------: |
| Without a project           |              67 |               66 |        133 |
| With the project            |             101 |              103 |        204 |
| Gained / lost               |          36 / 2 |           37 / 0 |     73 / 2 |

The counts without a project come from the pools of 2026-12-29, so the index had
a few more records in the second row.

98 answers stay out even with the project. By the exact dense rank of their best
summary inside the project:

| Rank      | Answers | What it means                                    |
| --------- | ------: | ------------------------------------------------ |
| 1-60      |      24 | The dense lane had it, the cut to 32 left it out |
| 61-200    |      17 | A deeper lane could reach it                     |
| > 200     |      45 | The summary does not resemble the question       |
| No vector |      12 | Only words can find it                           |

## 32 passages lose answers

The 204 questions whose answer is a candidate, every pair scored once with no
time limit, then replayed through production merging, links and evidence
selection. "Found" is an answer among the first eight results.

| Passages scored | First set: found / first of 101 | Second set: found / first of 103 | Lost / gained against all, both sets | Median seconds |
| --------------- | ------------------------------: | -------------------------------: | -----------------------------------: | -------------: |
| None            |                         59 / 40 |                          69 / 50 |                              44 / 20 |            0.0 |
| 16              |                         71 / 44 |                          71 / 53 |                              22 / 12 |            1.7 |
| 32              |                         71 / 52 |                          72 / 54 |                               12 / 3 |            3.4 |
| 40              |                         72 / 52 |                          77 / 59 |                                6 / 3 |            4.2 |
| 48              |                         72 / 50 |                          77 / 59 |                                5 / 2 |            5.0 |
| All (up to 64)  |                         73 / 52 |                          79 / 61 |                                    - |            6.4 |

- The first set tuned the reranker and shows almost no cost at 32: four lost, two
  gained. The second did not, and shows it: eight lost, one gained.
- 25 of the 204 answers sit in the second half of the candidates, so a cut at 32
  can never score them.
- Reranking itself is worth it: 152 found against 128 without it.

## Two hosted questions at once are not faster than one after the other

The hosted server answers one question at a time. Two questions of 64 public
passages (1,500 characters each) were scored on the same server, with four
threads and a limit of four cores, in turn and at once. Three rounds of each,
alternating the order.

| Median seconds until | The first is done | The second is done |
| -------------------- | ----------------: | -----------------: |
| In turn (today)      |               5.3 |               10.5 |
| At once              |              10.6 |               10.7 |

One question already uses the four cores, so sharing them only delays the first.
The lock stays. Serving two at once faster needs more cores or a cheaper model.

## Other ways to fill the 32 history places do not help

Both history lanes were captured once per question and fused again offline.

Weights: among the 285 questions with both lanes, the current 50/50 brings 190
answers to the history candidates. More weight for words (70/30) brings 176, more
weight for meaning (40/60) brings 169. The current weight stays.

One conversation often fills several places: the median pool has 21 different
conversations in 32 places. Taking one or two passages of each conversation
first, and repeats only to fill what is left, brings more answers in. It does not
bring more answers out. 219 questions whose answer some pool holds, all
candidates scored:

| History places       | Answer among the candidates | Found in the final eight | First | Gained / lost |
| -------------------- | --------------------------: | -----------------------: | ----: | ------------: |
| As today             |                         204 |                      152 |   113 |             - |
| Two per conversation |                         209 |                      150 |   107 |         2 / 4 |
| One per conversation |                         219 |                      145 |    98 |         2 / 9 |

The added answers were weak matches and the reranker left most of them low. The
removed repeats were often the passage it would have placed first. With 48
passages scored, two per conversation found 153 against 148 (seven gained, two
lost, sign test 0.18) but put fewer first (104 against 110). Neither change is
adopted: reaching the candidates is not enough when the passage is the wrong one.

## Limits

- The project of the answer was taken as known. A real question may carry
  another project or none.
- Seconds are the sum of single pairs on a shared server limited to four cores,
  two threads per process. Compare the rows with each other, not with production.
- A real request stops at its time budget, so it may score fewer than 64.
- Few answers change: 8 lost against 1 gained has a two-sided sign test of 0.04.
  The gaps between 40, 48 and 64 are too small to rank those three.

- The server was busy with other sites during the runs, and three rounds are few.
  The gap for the first question, 5.3 against 10.6, is far larger than the
  spread between rounds.

Nothing was changed in the search or on the running service.

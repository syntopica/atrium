# No score cutoff separates unanswerable questions on the calibration manuals

Keep the current floor. On 100 calibration questions, 20 of them without an answer in the manuals, the best cross-encoder score overlaps almost completely between the two groups. One unanswerable question scored 0.98, above the median of 0.31 for answerable ones. With every candidate scored, no cutoff stops an unanswerable question without also stopping an answerable one.

The supporting passage was always among the candidates. Retrieval put it in the first eight for 73 of 75 questions, so on these manuals the order matters more than the number of candidates.

Production is unchanged.

## Where the support starts

These are the 75 questions that two blind reviewers agreed a single passage answers.

| Measure | Before reranking | First 256 tokens | Focused window |
| --- | ---: | ---: | ---: |
| Support ranked first | 42 | 47 | 54 |
| Support in the first three | 58 | 64 | 67 |
| Mean reciprocal rank | 0.691 | 0.752 | 0.815 |
| Ranked first, English, of 37 | 19 | 21 | 28 |
| Ranked first, Spanish, of 38 | 23 | 26 | 26 |

The focused window improved seven ranks and lowered none against the current cut. All seven are in English. This repeats the [earlier window result](2026-12-29-focused-window.md) with both manuals searched together and through the production candidate order. It is the same question set, so it is not independent confirmation.

Reranking only the first four candidates put support first in 48 questions, against 47 with all sixteen. That is a reason to test fewer candidates on a larger corpus, not a result for one.

## What a cutoff would do

The table counts questions whose best score falls below the cutoff. A good cutoff stops many of the 20 unanswerable questions and none of the 80 answerable ones.

| Cutoff | Answerable stopped, of 80 | Unanswerable stopped, of 20 |
| ---: | ---: | ---: |
| -0.50 | 0 | 0 |
| -0.25 | 3 | 2 |
| 0.00 | 10 | 8 |
| 0.25 | 33 | 13 |
| 0.50 | 60 | 17 |

A random answerable question outscores a random unanswerable one 68% of the time, and 71% with the focused window. Chance is 50%. With only the first four candidates scored, which is what a busy server may reach, one more unanswerable question falls below zero and three more answerable ones do too.

The score measures whether a passage is about the topic, not whether it contains the answer. Abstention needs a different signal, such as checking the claimed answer against the passage. Another cutoff study on this score is not worth running.

## Other signals from the same scores

Checked later the same day on the same 100 questions, with every candidate scored. This is exploratory: the signals were computed first, and the bar was written down after seeing them. The bar for spending the sealed validation projects on a signal is a cutoff that stops at least 10 of the 20 unanswerable questions while stopping at most 4 of the 80 answerable ones.

| Signal | Answerable outscores unanswerable | Unanswerable stopped at a cost of 4 answerable |
| --- | ---: | ---: |
| Best score | 68% | 5 |
| Best score minus second best | 51% | 2 |
| Best score minus third best | 48% | 1 |
| Best score minus the median | 52% | 1 |
| Number of passages above zero | 69% | 0 |
| Best score plus its lead over the second | 63% | 3 |
| Retrieval and the reranker agree on the first passage | 53% | 0 |

None qualifies, so no validation run was made and the validation projects stay sealed. The number of passages above zero is a whole number, and its lowest cutoff already stops 10 answerable questions along with 8 unanswerable ones. The lead of the best passage and the agreement between retrieval and the reranker are at chance. Abstention cannot be built from these scores. A signal that reads the passage against the question's claim is a different mechanism and a separate piece of work.

## Protocol and limits

A disposable index held the two pinned manuals of the calibration projects, split into 16 passages by Atrium's own splitter. Production retrieval chose the order of the candidates. Every candidate was then scored with no time limit. The two reviewers judged each question against the passages without seeing scores or each other. They agreed on all 100, with 80 answerable and 20 not. Five of the 80 need more than one passage and are left out of the ranks. The [journal](2026-12-29-support-and-abstention.csv) holds ranks and scores without question text.

- Sixteen passages are few. A large archive offers more passages about the topic, which should make a cutoff worse rather than better.
- The unanswerable questions were written as near misses. A question about an unrelated subject is easier to reject.
- The two reviewers were instances of the same model, so their agreement does not rule out a shared mistake.
- The validation projects remain sealed. No validation question was scored.

## Full manual reading on 30 December

One reader saw calibration sheet A, with all numbered passages of each manual and its 50 shuffled questions. The reader had seen the aggregate class counts. Before inspecting per-question votes, the reader chose a sufficient passage or joint set for each question, leaving unsupported questions empty. The advance criteria were at least 10 correct abstentions, at most four false refusals and at least 95% exact support among accepted answerable questions.

| Manual | Correct abstentions | False refusals | Exact support |
| --- | ---: | ---: | ---: |
| Brain | 10/10 | 0/40 | 40/40 |
| Syntopica | 10/10 | 0/40 | 40/40 |

The following private-sheet positions make the comparison reproducible without publishing questions. Each digit names a passage, adjacent digits in one entry indicate joint support, and zero means abstain. Rows follow the table and use the original sheet A order. Compare each entry by question ID with both existing votes, accepting any single sufficient passage or the complete joint set.

```text
0 5 4 9 6 2 2 1 2 2 6 0 23 68 7 5 0 2 5 0 8 2 3 2 2 0 6 7 0 5 4 2 5 8 2 7 5 0 5 2 0 4 5 5 4 2 1 0 0 2
3 2 0 0 3 0 3 3 7 3 14 0 1 0 3 3 5 7 6 2 4 4 1 4 4 3 3 24 24 1 0 0 2 0 7 0 6 3 1 4 6 5 4 0 3 4 7 1 4 3
```

This measures what a reader can do with the entire correct manual. A deployed check would see retrieved excerpts under a deadline. Neither latency nor performance with missing passages was measured. The reserved inventory digest reproduced against 201 prior questions. Keep validation sealed pending independent support labels and a check for paraphrases.

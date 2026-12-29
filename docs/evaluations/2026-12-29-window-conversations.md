# The question-focused window loses on real conversations

Do not adopt the window. On 173 questions with known answers in a real archive, choosing the passage window that shares most words with the question lowered 22 ranks and raised 6 under the hosted eight-second limit. Answers in first place fell from 53 to 39. The [earlier gain](2026-12-29-focused-window.md) on two manuals did not carry over.

The same scores show that the first 32 candidates give what all 64 give, for about half the time. That is worth an independent test.

Production is unchanged.

## Window against the start of the passage

| Limit | Measure | First 256 tokens | Focused window |
| --- | --- | ---: | ---: |
| 3 s | Answer in the first eight, of 173 | 63 | 62 |
| 3 s | Answer first | 45 | 35 |
| 3 s | Mean reciprocal rank | 0.298 | 0.264 |
| 8 s | Answer in the first eight | 72 | 71 |
| 8 s | Answer first | 53 | 39 |
| 8 s | Mean reciprocal rank | 0.347 | 0.304 |
| None | Answer in the first eight | 73 | 73 |
| None | Answer first | 53 | 41 |

At eight seconds, the window recovered one answer and lost two. The chance of 22 or more changes in one direction out of 28, if both were equal, is 0.4% (two-sided sign test). English lost most: first places fell from 19 to 10 of 69, and from 34 to 29 of 104 in Spanish. On the 133 questions whose answer is a conversation, first places fell from 39 to 31.

Taking the higher of the two scores does not help either. With every candidate scored it put 43 answers first, against 53.

A likely reason is that the window lets every competing passage show its best matching words, while the start of a session record already holds its title and summary. This was not tested separately.

## How many candidates are worth scoring

These figures use the start of the passage and no time limit. Candidates alternate between history and notes, so 32 means sixteen of each.

| Candidates scored | Answer in the first eight | Answer first | Mean reciprocal rank | Median rerank time |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 47 | 25 | 0.194 | 0 s |
| 8 | 54 | 39 | 0.259 | 1.5 s |
| 16 | 65 | 46 | 0.309 | 3.0 s |
| 24 | 72 | 50 | 0.336 | 4.4 s |
| 32 | 73 | 55 | 0.355 | 5.8 s |
| 48 | 71 | 53 | 0.345 | 8.8 s |
| All, 63 on average | 73 | 53 | 0.349 | 11.3 s |

Scoring 32 recovered two answers and lost two against scoring all of them. Below 24 the losses are clear. The times come from a busy laptop and only their proportions matter.

## Protocol and limits

Each question kept its real candidates from a read-only copy of the retrieval step. Both readings of every candidate were scored in alternating order, 10,834 pairs in total. The replay then stopped each reading when its own measured time reached the limit and used production merging and evidence selection. A question counts as answered when one of its known sources is in the first eight. The [journal](2026-12-29-window-conversations.csv) holds ranks without question text.

- These questions were used before to tune reranking. They can reject a change, but they cannot confirm one.
- The answer was among the candidates for 85 of 173 questions. Only those can move.
- Each question has few known sources. Another passage that also answers it counts as a miss.
- The machine was heavily loaded, with a median of 0.18 s per pair. A faster host scores more pairs inside the same limit.
- Two reading orders of one model were compared. A longer cut or another model was not.

## Next step

Close the window idea. Test 32 candidates against 64 on questions that never tuned the reranker, and accept it only if it loses no answer that 64 finds. The reserved manuals cannot answer this, because each holds fewer than 32 passages.

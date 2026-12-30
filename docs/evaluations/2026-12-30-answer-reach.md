# Where the answers that never reach the reranker are (2026-12-30)

On two sets of private conversation questions, the conversation that holds the
answer was among the reranker's candidates for 85 of 173 and 66 of 159. This
note looks for the other 88 and 93. No question, title or identifier is
published.

## Method

The questions were asked without a project, as in the earlier evaluations. For
each one, the exact dense rank of its best summary was computed twice against
the live index (132,052 vectors): over all summaries, and only over summaries in
the workspace of the answer or below it, as the real project scope does.

## Result

The dense rank of the missing answers, for those with a vector:

| Rank     | First set, all | First set, own project | Second set, all | Second set, own project |
| -------- | -------------: | ---------------------: | --------------: | ----------------------: |
| 1-32     |              3 |                     29 |               2 |                      32 |
| 33-60    |              1 |                     10 |               3 |                       8 |
| 61-200   |              7 |                      8 |               5 |                      12 |
| 201-1500 |             16 |                     22 |              16 |                      19 |
| > 1500   |             51 |                      9 |              51 |                       6 |
| Total    |             78 |                     78 |              77 |                      77 |

- **Missing vectors are the smaller cause.** 26 of the 181 have none.
- **The missing project is the larger one.** Inside the right project, 79 of the
  155 enter the first 60 places that the dense lane hands to fusion, against 9
  without it.
- **56 stay beyond place 200 even with the project.** Those need another cause.
- About 92% of the logged real queries carry a project, so the unscoped
  evaluations describe the harder and rarer case.

## Limits

This is a rank in one lane, not an end-to-end result: the lexical lane, fusion
and reranking were not run with a project. The project of the answer was taken
as known. Nothing was changed in the search.

# The reranker often misses the decisive line of a long passage

Test a question-focused window next. The cross-encoder reads at most 256 tokens of the question and passage together, always from the start of the passage. On the two calibration projects, that cut hides all or part of the decisive line in 21 of 79 questions. Scoring the window that shares most words with the question moved eight supporting passages to first place and lowered none. It uses the same number of pairs.

Production is unchanged. This is one small calibration result on two manuals.

## A shorter cut would hide more

| Pair length in tokens | Decisive line fully visible, of 79 |
| ---: | ---: |
| 128 | 27 |
| 192 | 44 |
| 256, current | 58 |
| 384 | 68 |
| 512 | 75 |

This rejects cheaper pairs through a shorter cut, without running the model. A longer cut shows more but costs more per pair, and the [protected-depth trial](2026-12-29-protected-depth.md) found no spare time for that.

## Three ways to read a long passage

| Measure | First 256 tokens | Focused window | Best of all windows |
| --- | ---: | ---: | ---: |
| Support ranked first, of 79 | 49 | 57 | 56 |
| Support in the first three | 71 | 73 | 72 |
| Mean reciprocal rank | 0.770 | 0.829 | 0.818 |
| Ranked first when the line was hidden, of 21 | 10 | 17 | 18 |
| Ranked first when it was visible, of 58 | 39 | 40 | 38 |
| Ranked first, English, of 40 | 23 | 30 | 28 |
| Ranked first, Spanish, of 39 | 26 | 27 | 28 |
| Pairs scored | 631 | 631 | 1,067 |

Against the current cut, the focused window improved eight ranks and worsened none. Scoring every window improved eleven and worsened seven, at 69% more pairs. Nearly all the focused gain is in English. The manuals are in English, so a Spanish question shares few words with them and usually keeps the start of the passage.

## Protocol and limits

Atrium's own splitter turned the two pinned manuals into 9 and 7 passages. The decisive lines are the ones two reviewers marked earlier, described in the [reservation report](2026-12-28-reservation.md). A passage counts as support when it contains either marked line. One of the 80 answerable questions was left out because its line was split between passages. Each question was ranked only against passages of its own manual, with no time limit.

The [window rule](../../benchmarks/memory_compare/focused_window.py) was fixed before the first score. Windows overlap by half, words of four or more letters count once and ties keep the start. The published helper picks the same window as the trial on all 631 pairs. The [journal](2026-12-29-focused-window.csv) holds ranks without question text.

- Sixteen passages are few, and questions about one passage are not independent. The counts carry no confidence claim.
- The questions were written from the manuals, which favors shared words. Real questions may share fewer.
- The time to choose a window was not measured.
- Conversation records, other languages and the effect on abstention were not tested.
- The person who ran this had seen some validation question texts. No validation question was scored.

## Next step

Repeat the comparison on conversation passages, with Spanish questions and the real deadline. Accept it only if no supported answer is lost and p95 does not rise. Then evaluate the validation projects once.

```sh
uv run --extra server pytest -n0 -q tests/test_focused_window.py
```

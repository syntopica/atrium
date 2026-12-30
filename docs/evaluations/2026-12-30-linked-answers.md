# A linked answer can lose its place

Keep the default ordering. The [204-question replay](2026-12-30-scoped-candidates.md) measured gains on conversation answers. A controlled example shows the cost when only a linked page has the answer.

The synthetic routing directory links to seven zones in order. Each zone has a different destination, absent from the directory and the scored conversation. The query names the zone. The test checks that the destination actually appears in a linked excerpt among eight results. It fixes root scores to isolate ordering and uses the words lane.

| Ordering | Destinations found | Missing positions |
| --- | ---: | --- |
| Default | 7/7 | None |
| Reserve a history slot | 6/7 | 7 |
| Defer sibling links | 4/7 | 5, 6, 7 |

These are seven positions in one directory. They establish a counterexample to lossless promotion. They cannot estimate how often a real user asks for the last destination. A replacement needs independent mixed questions with both conversation and linked answers.

```sh
uv run --extra server pytest -n0 -q tests/test_context_policy.py tests/test_history_reservation.py
```

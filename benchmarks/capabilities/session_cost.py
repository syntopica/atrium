"""Charge full passages or exact prior-turn references to each project session."""

from collections import Counter, defaultdict
from collections.abc import Callable


def session_cost(
    turns: list[tuple[str, list[tuple[str, str, str]], set[str]]],
    window: int,
    tokens: Callable[[str], int],
    *,
    keep: int = 0,
) -> dict[str, int]:
    """Never refresh the retention window when emitting a reference."""
    if window < 0 or keep < 0:
        raise ValueError("Invalid retention window")
    clocks: Counter[str] = Counter()
    accumulated: Counter[str] = Counter()
    history: dict[str, dict[tuple[str, str, str], tuple[int, int]]] = defaultdict(dict)
    counts: Counter[str] = Counter(
        full=0,
        references=0,
        complete=0,
        complete_after_reset=0,
        complete_last_turn=0,
        negative_returned=0,
    )
    for project, passages, required in turns:
        clocks[project] += 1
        turn = clocks[project]
        prior = history[project]
        available: set[str] = set()
        current: set[str] = set()
        recent: set[str] = set()
        for position, passage in enumerate(passages, 1):
            key, _, text = passage
            size = tokens(text)
            previous = prior.get(passage)
            if (
                position > keep
                and previous is not None
                and 0 < turn - previous[0] <= window
                and (cost := tokens(f"See {previous[0]}.{previous[1]}")) < size
            ):
                counts["references"] += 1
                size = cost
                if previous[0] == turn - 1:
                    recent.add(key)
            else:
                counts["full"] += 1
                prior[passage] = (turn, position)
                current.add(key)
                recent.add(key)
            available.add(key)
            counts["tokens"] += size
            accumulated[project] += size
        counts["cumulative_tokens"] += accumulated[project]
        counts["complete"] += int(bool(required) and required <= available)
        counts["complete_after_reset"] += int(bool(required) and required <= current)
        counts["complete_last_turn"] += int(bool(required) and required <= recent)
        counts["negative_returned"] += int(not required and bool(passages))
    return {"sessions": len(clocks), "turns": len(turns), **counts}

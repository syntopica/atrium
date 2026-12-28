"""Offline alternative to moving every extra link behind every root."""

from atrium.retrieve.hit import Hit


def reserve_scored_history(
    candidates: list[tuple[Hit, str, str | None]], limit: int, excluded: set[str]
) -> list[tuple[Hit, str, str | None]]:
    """Move the next scored conversation over siblings occupying the final slot.

    Never cross a direct root, sacrifice the first supporting link or advance
    an unscored tail. Exclude retirement mentions and superseded history.
    """
    if limit <= 1 or len(candidates) <= limit:
        return candidates
    parent = candidates[limit - 1][2]
    if parent is None or candidates[limit - 2][2] != parent:
        return candidates
    if any(via == "history" for _, via, _ in candidates[:limit]):
        return candidates
    for index in range(limit, len(candidates)):
        hit, via, origin = candidates[index]
        if origin == parent:
            continue
        if via == "history" and hit.lane == "reranked" and hit.record_id not in excluded:
            result = candidates.copy()
            result.insert(limit - 1, result.pop(index))
            return result
        break
    return candidates

"""Cap each source at one result, optionally refilling from one extra page."""

from typing import Any


def grouped(
    keys: list[str], documents: dict[str, dict[str, Any]], *, refill: bool = False, limit: int = 8
) -> list[str]:
    """Keep the original order and enforce the extra page bound."""
    seen = set()
    selected = []
    for key in keys[: limit * (2 if refill else 1)]:
        source = documents[key]["source"]
        if source not in seen:
            selected.append(key)
            seen.add(source)
        if len(selected) == limit:
            break
    return selected

"""Simulate one bounded follow-up from the same five roots."""

from typing import Any


def expansion(
    mode: str, order: list[str], documents: dict[str, dict[str, Any]]
) -> tuple[list[str], str, int]:
    """Count every exposed menu character, including options that do not get read."""
    roots = order[:5]
    targets = list(
        dict.fromkeys(t for key in roots for t in documents[key]["links"] if t not in roots)
    )
    if mode == "eager":
        return roots + targets[:3], "", 0
    if mode == "roots" or not targets:
        return roots, "", 0
    menu = targets[:3] if mode == "menu" else targets
    hint = "Read one linked passage by number.\n" + "\n".join(
        f"{n} {documents[k]['text'][:48]}" for n, k in enumerate(menu, 1)
    )
    choice = min(menu, key=order.index)
    return [*roots, choice], hint, 1

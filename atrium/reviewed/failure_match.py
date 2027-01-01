"""Search only the admitted failure interval of a reviewed procedure."""

from typing import Any


def failure_match(review: dict[str, Any], phrases: tuple[str, ...]) -> bool:
    """Ignore case and whitespace without searching other cited fields."""
    failure = review["evidence"]["failure"]["text"]
    normalized = " ".join(failure.casefold().split())
    return all(phrase in normalized for phrase in phrases)

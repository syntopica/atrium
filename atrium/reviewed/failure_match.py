"""Search only the admitted failure interval of a reviewed procedure."""

from typing import Any


def failure_match(review: dict[str, Any], phrase: str) -> bool:
    """Ignore case and whitespace without searching other cited fields."""
    failure = review["evidence"]["failure"]["text"]
    return phrase in " ".join(failure.casefold().split())

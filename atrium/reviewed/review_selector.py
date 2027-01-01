"""One exact topic lookup with an optional discovery revision."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ReviewSelector:
    """Bind the requested topic to its note and, when provided, its source revision."""

    kind: str
    note: str
    topic: str
    revision: str | None = None

"""One independently reviewed passage in a frozen evidence inventory."""

from dataclasses import dataclass
from datetime import datetime

from benchmarks.inspector.passage import Passage


@dataclass(frozen=True)
class Evidence:
    """Each alternative is a complete set of jointly required source passages."""

    passage: Passage
    observed: datetime | None
    effective: datetime | None
    expires: datetime | None = None
    alternatives: tuple[frozenset[Passage], ...] = ()
    withdrawn: datetime | None = None

    def __post_init__(self) -> None:
        """Reject ambiguous boundaries and empty proofs."""
        for moment in (self.observed, self.effective, self.expires, self.withdrawn):
            if moment is not None and moment.utcoffset() is None:
                raise ValueError("Offset required")
        if self.expires and self.effective and self.expires <= self.effective:
            raise ValueError("Invalid effective interval")
        if self.withdrawn and (not self.observed or self.withdrawn <= self.observed):
            raise ValueError("Invalid observation interval")
        if any(not group for group in self.alternatives):
            raise ValueError("Empty support set")

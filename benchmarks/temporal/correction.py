"""An operator-confirmed invalidation, separate from a relevance judgment."""

from dataclasses import dataclass
from datetime import datetime

from benchmarks.inspector.passage import Passage


@dataclass(frozen=True)
class Correction:
    """Stop relying on an exact span for effective dates at or after a boundary."""

    target: Passage
    effective: datetime
    recorded: datetime
    withdrawn: datetime | None = None

    def __post_init__(self) -> None:
        """Require a nonempty interval on the knowledge clock."""
        for moment in (self.effective, self.recorded, self.withdrawn):
            if moment is not None and moment.utcoffset() is None:
                raise ValueError("Offset required")
        if self.withdrawn and self.withdrawn <= self.recorded:
            raise ValueError("Withdrawal must follow recording")

    def applies(self, effective_at: datetime, known_at: datetime) -> bool:
        """Withdrawal restores the prior state starting at its recording instant."""
        return (
            self.effective <= effective_at
            and self.recorded <= known_at
            and (self.withdrawn is None or known_at < self.withdrawn)
        )

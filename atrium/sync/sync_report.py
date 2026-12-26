"""What one pass did."""

from dataclasses import dataclass, field


@dataclass
class SyncReport:
    """Counts only: nothing here names a record, a page or a key."""

    sent: int = 0
    refused: dict[str, int] = field(default_factory=dict)
    pages_sent: int = 0
    pages_removed: int = 0
    pages_held: int = 0
    received: int = 0
    held_back: int = 0

    def refuse(self, reason: str) -> None:
        """Count one item the server would not or could not take."""
        self.refused[reason] = self.refused.get(reason, 0) + 1

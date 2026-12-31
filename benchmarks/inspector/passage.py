"""A required interval in redacted evidence."""

from dataclasses import dataclass

from atrium.feedback.valid_revision import valid_revision


@dataclass(frozen=True)
class Passage:
    """Identify one expected revision and half-open redacted character range."""

    record_id: str
    revision: str
    start: int
    end: int

    def __post_init__(self) -> None:
        """Reject ambiguous targets before opening a search."""
        if (
            not isinstance(self.record_id, str)
            or not self.record_id.strip()
            or not valid_revision(self.revision)
            or type(self.start) is not int
            or type(self.end) is not int
            or not 0 <= self.start < self.end
        ):
            raise ValueError("Invalid passage")

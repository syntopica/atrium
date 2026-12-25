"""One line of the access log."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AccessEntry:
    """Who asked for what and how it ended; never a question or a text."""

    at: str
    key: str
    operation: str
    status: int
    record_ids: list[str]
    milliseconds: int
    bytes: int

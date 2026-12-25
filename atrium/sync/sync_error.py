"""Why connecting or syncing stopped, in one line that is safe to print."""

from typing import Any


class SyncError(Exception):
    """A message with no key and no answer body; ``status`` is the HTTP one, if any."""

    def __init__(self, message: str, status: int | None = None, detail: Any = None) -> None:
        """Keep the parsed answer of a refusal in ``detail``, never in the message."""
        super().__init__(message)
        self.status = status
        self.detail = detail

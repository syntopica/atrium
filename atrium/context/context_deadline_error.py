"""The caller no longer has time for another retrieval stage."""

import time


class ContextDeadlineError(Exception):
    """Distinguish a spent request from a failed model that should try the word lane."""

    @staticmethod
    def check(deadline: float | None) -> None:
        """Stop before another stage starts, even after a blocked native call."""
        if deadline is not None and time.monotonic() >= deadline:
            raise ContextDeadlineError

"""The limit on wrong keys, shared by every caller."""

import time
from collections import deque


class FailedAttempts:
    """Count wrong attempts over the last minute.

    One count for everyone: behind a proxy or a socket all clients look alike.
    """

    def __init__(self) -> None:
        """Start with nothing counted."""
        self.times: deque[float] = deque(maxlen=60)

    def limited(self) -> bool:
        """Count one wrong attempt; say whether it is past the 60 a minute allows."""
        now = time.monotonic()
        while self.times and now - self.times[0] >= 60:  # noqa: PLR2004 -- one minute
            self.times.popleft()
        if len(self.times) == self.times.maxlen:
            return True
        self.times.append(now)
        return False

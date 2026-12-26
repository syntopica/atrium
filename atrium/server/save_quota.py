"""Per-key storage allowance for a running server."""

from collections import defaultdict, deque
from collections.abc import Iterator
from contextlib import contextmanager
from time import monotonic

from atrium.server.hosted_refusal_error import HostedRefusalError


class SaveQuota:
    """Track only timestamps and byte counts of successful saves."""

    max_saves = 300
    max_bytes = 50_000_000

    def __init__(self) -> None:
        self.saved: dict[str, deque[tuple[float, int]]] = defaultdict(deque)

    @contextmanager
    def reserve(self, key_id: str, size: int) -> Iterator[None]:
        """Under the server data lock, charge a new memory only once it is published."""
        saved = self.saved[key_id]
        cutoff = monotonic() - 86400
        while saved and saved[0][0] <= cutoff:
            saved.popleft()
        if (
            len(saved) >= self.max_saves
            or sum(amount for _, amount in saved) + size > self.max_bytes
        ):
            raise HostedRefusalError(
                "remember allows 300 saves and 50 MB of text per key in any 24 hours"
            )
        yield
        saved.append((monotonic(), size))

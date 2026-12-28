"""A lock that serves its waiters in the order they came."""

import threading
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager

from atrium.context.context_deadline_error import ContextDeadlineError


class TurnLock:
    """Like ``threading.Lock``, but first come, first served.

    The embedding of received records releases this lock and takes it again at
    once. A plain lock may hand it straight back, and a question would then wait
    for every batch.
    """

    def __init__(self) -> None:
        """Start free."""
        self._turns = threading.Condition()
        self._queue: deque[int] = deque()
        self._taken = 0
        self._serving = 0

    def __enter__(self) -> None:
        """Wait for every caller that arrived earlier."""
        self._acquire(None)

    @contextmanager
    def until(self, deadline: float) -> Iterator[None]:
        """Join the same queue, withdrawing if the caller runs out of time."""
        self._acquire(deadline)
        try:
            yield
        finally:
            self.__exit__()

    def _acquire(self, deadline: float | None) -> None:
        with self._turns:
            turn = self._taken
            self._taken += 1
            self._queue.append(turn)
            try:
                timeout = None if deadline is None else max(0.0, deadline - time.monotonic())
                if not self._turns.wait_for(lambda: self._queue[0] == turn, timeout):
                    raise ContextDeadlineError
                # Another turn may have finished as the timeout fired.
                ContextDeadlineError.check(deadline)
            except BaseException:
                self._queue.remove(turn)
                self._serving += 1
                self._turns.notify_all()
                raise

    def __exit__(self, *_: object) -> None:
        """Let the next caller in."""
        with self._turns:
            self._queue.popleft()
            self._serving += 1
            self._turns.notify_all()

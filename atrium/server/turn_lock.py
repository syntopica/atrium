"""A lock that serves its waiters in the order they came."""

import threading


class TurnLock:
    """Like ``threading.Lock``, but first come, first served.

    The embedding of received records releases this lock and takes it again at
    once. A plain lock may hand it straight back, and a question would then wait
    for every batch.
    """

    def __init__(self) -> None:
        """Start free."""
        self._turns = threading.Condition()
        self._taken = 0
        self._serving = 0

    def __enter__(self) -> None:
        """Wait for every caller that arrived earlier."""
        with self._turns:
            turn = self._taken
            self._taken += 1
            self._turns.wait_for(lambda: self._serving == turn)

    def __exit__(self, *_: object) -> None:
        """Let the next caller in."""
        with self._turns:
            self._serving += 1
            self._turns.notify_all()

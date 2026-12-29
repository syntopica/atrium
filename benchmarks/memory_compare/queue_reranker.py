"""Offline context reranker for replaying a changing FIFO queue."""

from collections.abc import Callable
from time import monotonic

from atrium.context.context_reranker import ContextReranker
from atrium.context.finish_margin_s import FINISH_MARGIN_S
from benchmarks.memory_compare.queue_budget import queue_budget


class QueueReranker:
    """Use one instance per request and a fresh waiter snapshot before each pair."""

    def __init__(
        self,
        model: ContextReranker,
        client_deadline: float,
        waiting: Callable[[], tuple[float, ...]],
        protected: int = 0,
    ) -> None:
        """Ignore the queue until ``protected`` pairs are scored; 0 shares at once."""
        self._model = model
        self._deadline = client_deadline - FINISH_MARGIN_S
        self._waiting = waiting
        self._start: float | None = None
        self._protected = protected

    def score(self, query: str, texts: list[str], deadline: float) -> list[float]:
        """Keep the original start even when a waiter joins or withdraws."""
        if self._start is None:
            self._start = monotonic()
        limit = min(deadline, self._deadline)
        if self._protected <= 0:
            limit = queue_budget(self._start, limit, self._waiting())
        if monotonic() >= limit:
            raise TimeoutError("rerank deadline passed")
        scores = self._model.score(query, texts, limit)
        self._protected -= len(scores)
        return scores

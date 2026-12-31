"""Opt-in controls for local retrieval comparisons."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ContextPolicy:
    """Vary each treatment independently. The empty policy reproduces production."""

    diverse_links: bool = False
    minimum_peak: float | None = None
    link_chars: int | None = None
    reserve_history: bool = False
    history_chars: int | None = None

    def __post_init__(self) -> None:
        """Reject impossible budgets and unordered thresholds."""
        maximum = 2000
        if self.history_chars is not None and (
            type(self.history_chars) is not int
            or not 1 <= self.history_chars <= maximum
            or self.reserve_history
        ):
            raise ValueError("Use 1 to 2000 history characters without slot reservation")
        if self.link_chars is not None and self.link_chars < 1:
            raise ValueError("link_chars must be positive")
        if self.minimum_peak is not None and not math.isfinite(self.minimum_peak):
            raise ValueError("minimum_peak must be finite")

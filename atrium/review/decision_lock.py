"""Serialize local decisions with receipt of hosted memories."""

import fcntl
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def decision_lock(state: Path) -> Iterator[None]:
    """Hold only for local ledger and index work, never over a network call."""
    state.mkdir(parents=True, exist_ok=True)
    with (state / "decisions.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield

"""Let one re-key pass at a time read and move a registry's records."""

import fcntl
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def hold_rekey_lock(registry: Path) -> Iterator[None]:
    """Hold ``rekey.lock`` from the first record read to the last one moved."""
    registry.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (registry / "rekey.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield

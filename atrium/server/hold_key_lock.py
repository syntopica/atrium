"""Serialize the changes to the server's keys."""

import fcntl
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def hold_key_lock(data: Path) -> Iterator[None]:
    """Hold ``keys.lock`` exclusively, so a check and its append are one step.

    A file of its own: ``append_ledger`` locks ``keys.jsonl`` itself, and a
    second flock on that file from this process would wait for itself.
    """
    descriptor = os.open(data / "keys.lock", os.O_WRONLY | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)

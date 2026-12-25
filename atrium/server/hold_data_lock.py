"""Make the writers of a server folder take turns, across threads and processes."""

import fcntl
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def hold_data_lock(data: Path, name: str = "index") -> Iterator[None]:
    """Hold ``<name>.lock`` exclusively; not reentrant.

    ``index`` guards every write of the index and of what it is built from,
    ``files`` only the comparison and replacement of a source file.
    """
    descriptor = os.open(data / f"{name}.lock", os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)

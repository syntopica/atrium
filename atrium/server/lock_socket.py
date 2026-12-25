"""Keep other servers off a socket path while this process lives."""

import fcntl
import os
from pathlib import Path


def lock_socket(path: Path) -> None:
    """Lock ``<path>.lock`` until the process ends.

    A stopping server no longer listens while it drains, yet still removes ``path``
    afterwards. The lock file stays: removing it would let two servers each lock one.

    Raises:
        OSError: When another process holds the lock.
    """
    # Never closed: the lock goes with the process.
    descriptor = os.open(f"{path}.lock", os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(descriptor)
        raise OSError(f"{path} is already served by another process") from None

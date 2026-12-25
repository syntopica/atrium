"""One sync at a time per state folder."""

import fcntl
from pathlib import Path
from typing import TextIO


def sync_lock(state: Path) -> TextIO:
    """Return the handle holding the lock, or raise ``BlockingIOError``; closing releases."""
    path = state / "sync" / "lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise
    return handle

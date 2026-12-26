"""Keep a server index and its journal private to its owner."""

import os
import shlex
import stat
from pathlib import Path


def require_private_data(data: Path) -> None:
    """Refuse shared storage and restrict existing SQLite files to the server user."""
    if data.stat().st_mode & 0o077:
        raise ValueError(f"server data is open to others. Run chmod 700 {shlex.quote(str(data))}")
    for suffix in ("", "-wal", "-shm"):
        path = data / ("index.sqlite3" + suffix)
        try:
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            continue
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError(f"expected a private regular file at {path}")
            os.fchmod(descriptor, 0o600)
        finally:
            os.close(descriptor)

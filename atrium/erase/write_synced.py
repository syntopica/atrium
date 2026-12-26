"""Write a file and flush it to disk, ready to be renamed into place."""

import os
from pathlib import Path


def write_synced(path: Path, content: bytes) -> None:
    """Write ``content`` to ``path`` and fsync it."""
    with path.open("wb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())

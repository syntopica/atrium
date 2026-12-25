"""Replace one file of the server folder so a reader never sees part of it."""

import os
import tempfile
from pathlib import Path

from atrium.forget.fsync_directory import fsync_directory
from atrium.server.inside_folder import inside_folder


def publish_bytes_atomically(data: Path, target: Path, content: bytes) -> None:
    """Write beside ``target`` with mode 0600, fsync, then rename over it."""
    inside_folder(data, target).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        Path(temporary).replace(target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    fsync_directory(target.parent)

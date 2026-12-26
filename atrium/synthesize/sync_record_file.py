"""Make a hosted memory durable before acknowledging its receipt."""

import os
from pathlib import Path

from atrium.forget.fsync_directory import fsync_directory


def sync_record_file(path: Path) -> None:
    """Sync even on a retry after a previous fsync failed."""
    with path.open("rb") as handle:
        os.fsync(handle.fileno())
    fsync_directory(path.parent)

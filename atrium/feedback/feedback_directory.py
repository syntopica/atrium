"""Constrain feedback to a private, independently retained destination."""

import os
from pathlib import Path

from atrium.state.archive_path import archive_path
from atrium.state.instance_directory import instance_directory


def feedback_directory(configured: str, state: Path) -> Path:
    """Reject paths inside disposable state or the canonical data repositories."""
    path = Path(configured)
    if not path.is_absolute():
        raise ValueError("Expected an absolute feedback path")
    directory = path.resolve()
    protected = [state.resolve(), archive_path().parent.resolve()]
    instance = instance_directory()
    if instance is not None:
        protected.append(instance.resolve())
    if any(directory.is_relative_to(root) for root in protected):
        raise ValueError("Protected feedback destination")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    metadata = directory.lstat()
    if directory.is_symlink() or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
        raise ValueError("Expected an owner-only feedback directory")
    return directory

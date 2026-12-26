"""Persist the renames and removals made anywhere under a directory."""

from pathlib import Path

from atrium.forget.fsync_directory import fsync_directory


def fsync_directory_tree(directory: Path) -> None:
    """Fsync ``directory`` and every directory below it; an absent one is nothing to do.

    All of them, not only those this run changed: a run that died after removing
    a file left nothing by which the retry could tell where it had been.
    """
    if not directory.is_dir():
        return
    fsync_directory(directory)
    for path in directory.rglob("*"):
        if path.is_dir():
            fsync_directory(path)

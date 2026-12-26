"""Enumerate the server's registry without masking a failed directory read."""

from collections.abc import Iterator
from pathlib import Path

from atrium.server.inside_folder import inside_folder


def registry_paths(data: Path) -> Iterator[Path]:
    """An absent registry is empty; permission and I/O failures must propagate."""
    folder = data / "synthesis" / "records"
    try:
        for path in folder.iterdir():
            if path.suffix == ".json":
                yield inside_folder(data, path)
    except FileNotFoundError:
        return

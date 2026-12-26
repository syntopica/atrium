"""Private scratch space for one rebuild, without deleting another run's files."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from atrium.server.inside_folder import inside_folder


@contextmanager
def rebuild_directory(data: Path) -> Iterator[Path]:
    """Leave a preexisting rebuild folder and everything in it alone."""
    root = data / "rebuild"
    created = not root.exists()
    root.mkdir(mode=0o700, exist_ok=True)
    inside_folder(data, root / "index.sqlite3")
    try:
        with TemporaryDirectory(dir=root, prefix="run-") as directory:
            yield Path(directory)
    finally:
        if created and not any(root.iterdir()):
            root.rmdir()

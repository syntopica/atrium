"""Create one file only its owner can read, in folders of the same kind."""

import os
from pathlib import Path


def write_private_file(root: Path, relative: str, content: bytes) -> None:
    """Write ``root/relative``; folders get mode 0700 and the file 0600 from the start."""
    folder = root
    *parents, name = relative.split("/")
    for part in parents:
        folder = folder / part
        folder.mkdir(mode=0o700, exist_ok=True)
    descriptor = os.open(folder / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(content)

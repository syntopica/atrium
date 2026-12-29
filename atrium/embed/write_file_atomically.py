"""Replace a file's content so that a reader sees all of it or none of it."""

import os
import tempfile
from pathlib import Path


def write_file_atomically(path: Path, content: bytes, mode: int) -> None:
    """Write ``content`` beside ``path`` and rename it over ``path``.

    ``mode`` is set explicitly because a temporary file is readable by its owner
    only, and a service may read the model as another user.
    """
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.")
    staged = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        staged.chmod(mode)
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)

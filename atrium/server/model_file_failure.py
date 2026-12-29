"""Say why opening one cached model file would fail, without writing or loading."""

import os
from pathlib import Path


def model_file_failure(path: str, *, materialized: bool) -> str | None:
    """Return why the file at ``path`` cannot be opened by this user, or None.

    ``materialized`` marks a file that ``materialized_model_file`` replaces when
    it is a symbolic link, which needs a writable folder. ``os.access`` answers
    for a read-only filesystem as well as for the permission bits.
    """
    file = Path(path)
    try:
        with file.open("rb"):
            pass
    except OSError as error:
        return f"cannot read it ({type(error).__name__})"
    if materialized and file.is_symlink() and not os.access(file.parent, os.W_OK | os.X_OK):
        return "it is a symbolic link in a folder that cannot be written"
    return None

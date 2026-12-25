"""Keep every write of a sync inside the server folder."""

from pathlib import Path


def inside_folder(data: Path, target: Path) -> Path:
    """Return ``target`` once its folder, symlinks followed, is inside ``data``.

    Raises:
        OSError: a symlink would lead the write or removal outside.
    """
    if not target.parent.resolve().is_relative_to(data.resolve()):
        raise OSError("a path of the server folder leads outside it")
    return target

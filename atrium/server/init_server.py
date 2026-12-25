"""Create a server folder with its settings and its first key."""

import json
import os
from dataclasses import asdict
from pathlib import Path

from atrium.forget.fsync_directory import fsync_directory
from atrium.server.add_key import add_key
from atrium.server.server_settings import ServerSettings


def init_server(data: Path, settings: ServerSettings) -> str:
    """Set ``data`` up and return the source key.

    Raises:
        FileExistsError: the folder already holds a server.
        ValueError: the folder holds other files and is open to others.
    """
    target = data / "server.json"
    if target.exists():
        raise FileExistsError(f"{target} already exists")
    data.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not any(data.iterdir()):
        data.chmod(0o700)
    elif data.stat().st_mode & 0o077:
        # Not ours to close: this may be a home or a shared folder named by mistake.
        raise ValueError(f"{data} is not empty and is open to others; use a new folder")
    # O_EXCL: of two concurrent inits, only one may create the server.
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump(asdict(settings), handle, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    fsync_directory(data)
    return add_key(data, "source", frozenset({"sync"}), source=True)

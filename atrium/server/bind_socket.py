"""The Unix socket the server listens on, bound before anything serves it."""

import os
import socket
import stat
from pathlib import Path


def bind_socket(path: Path) -> socket.socket:
    """Return a listening socket at ``path`` with mode 0660.

    The server binds it itself because uvicorn creates its own with mode 0666.

    Raises:
        PermissionError: others have access to the folder of ``path``.
        OSError: ``path`` is served already, or is something else than a socket.
    """
    if path.parent.stat().st_mode & 0o027:
        raise PermissionError(
            f"{path.parent} is group-writable or open to others; close it (mode 2710 or 0700)"
        )
    if path.is_symlink() or path.exists():
        if not stat.S_ISSOCK(path.lstat().st_mode):
            raise OSError(f"{path} exists and is not a socket")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as probe:
            try:
                probe.connect(str(path))
            except ConnectionRefusedError:
                path.unlink()
            else:
                raise OSError(f"{path} is already served by another process")
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    old_mask = os.umask(0o117)
    try:
        listener.bind(str(path))
    except OSError:
        listener.close()
        raise
    finally:
        os.umask(old_mask)
    # At once: a bound socket that does not listen yet looks dead to a second server.
    listener.listen()
    return listener

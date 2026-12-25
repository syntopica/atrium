"""Run work again only when the files it reads changed since it last succeeded."""

import hashlib
from collections.abc import Callable
from pathlib import Path

from atrium.server.publish_bytes_atomically import publish_bytes_atomically


def apply_when_changed(
    data: Path, name: str, files: list[Path], work: Callable[[Path], None]
) -> None:
    """Call ``work(data)`` and record what it applied in ``applied-<name>``.

    Comparing with that record, not with a flag, means a crash or a failure
    anywhere leaves the work to be done at the next call.
    """
    if not any(file.exists() for file in files):
        return
    digest = "".join(
        hashlib.sha256(file.read_bytes()).hexdigest() if file.exists() else "-" for file in files
    ).encode()
    applied = data / f"applied-{name}"
    if applied.exists() and applied.read_bytes() == digest:
        return
    work(data)
    publish_bytes_atomically(data, applied, digest)

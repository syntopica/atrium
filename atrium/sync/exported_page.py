"""One note page as this computer sends it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ExportedPage:
    """A redacted page; ``sha256`` is the original file's, ``path`` is inside its root."""

    provider: str
    role: str
    path: str
    sha256: str
    text: str

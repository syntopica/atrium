"""Where this computer's server is and how to enter it."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Connection:
    """The address, the key and, per provider, the folder whose pages are sent."""

    url: str
    key: str | None = field(repr=False)
    pages: dict[str, Path]

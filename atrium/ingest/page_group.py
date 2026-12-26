"""One independently refreshed group of page trees."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PageGroup:
    """A provider owns its own sweep and reads only its configured directories."""

    provider: str
    repository: Path
    directories: tuple[Path, ...]
    excluded: tuple[Path, ...]

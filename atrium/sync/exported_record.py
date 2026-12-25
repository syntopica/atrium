"""One registry record as this computer sends it."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ExportedRecord:
    """A redacted registry record and the project the local index gives it."""

    job_key: str
    record: dict[str, Any]
    project: str | None

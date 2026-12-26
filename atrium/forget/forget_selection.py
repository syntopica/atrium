"""The operator's selection for a forget pass."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ForgetSelection:
    """Select the retirement, restore or echo rule and its optional full export."""

    restore: str | None
    echoes: bool
    materialized: Path | None

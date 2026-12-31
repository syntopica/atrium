"""Scope the reversible historical policy to one explicitly selected ledger."""

import os
from pathlib import Path


def rank_retired(ledger: Path) -> bool:
    """Other instances, including test stores, keep their original decisions."""
    selected = os.getenv("ATRIUM_RANK_RETIRED_LEDGER")
    return bool(selected and Path(selected).is_absolute() and ledger.resolve() == Path(selected))

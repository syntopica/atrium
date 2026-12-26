"""Where an unfinished erasure records what it still owes."""

from pathlib import Path


def erasure_journal_file(state: Path, generation: str) -> Path:
    """Return the journal of the erasure whose plan targets ``generation``."""
    return state / f"erase-{generation}.journal.json"

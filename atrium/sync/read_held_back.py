"""The job keys and pages the owner keeps on this computer."""

from pathlib import Path


def read_held_back(state: Path) -> frozenset[str]:
    """Return each line of ``<state>/sync/held-back.txt``: a job key or ``provider/path``."""
    path = state / "sync" / "held-back.txt"
    if not path.exists():
        return frozenset()
    lines = path.read_text(encoding="utf-8").splitlines()
    return frozenset(line.strip() for line in lines if line.strip())

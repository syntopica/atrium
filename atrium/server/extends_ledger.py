"""Require a source's earlier decisions to survive each replacement."""

import json
from pathlib import Path


def extends_ledger(target: Path, content: bytes) -> bool:
    """Compare events in order, ignoring empty lines, JSON formatting and a cut tail."""
    incoming = (json.loads(line) for line in content.split(b"\n") if line)
    with target.open("rb") as current:
        complete = (line for line in current if line.endswith(b"\n") and line != b"\n")
        return all(next(incoming, None) == json.loads(line) for line in complete)

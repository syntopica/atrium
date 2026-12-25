"""Read every add and revoke event of the server's keys, oldest first."""

import fcntl
import json
from pathlib import Path
from typing import Any


def read_key_events(data: Path) -> list[dict[str, Any]]:
    """Return the events of ``keys.jsonl``; an absent file holds none.

    A final line without its newline is an append that never returned, and is
    skipped. A damaged line anywhere else raises: reading past it could bring a
    revoked key back.
    """
    path = data / "keys.jsonl"
    if not path.exists():
        return []
    with path.open("rb") as handle:
        fcntl.flock(handle, fcntl.LOCK_SH)
        text = handle.read().decode("utf-8")
    return [json.loads(line) for line in text.split("\n")[:-1]]

"""Every event of an append-only ledger, oldest first."""

import fcntl
import json
from pathlib import Path
from typing import Any


def ledger_events(ledger: Path) -> list[dict[str, Any]]:
    """Return the events; an absent ledger holds none.

    A final line without its newline is a write a crash cut short, and is
    skipped: the append that wrote it never returned, so nothing relied on it.
    A malformed line anywhere else raises, because a ledger read past a damaged
    line would serve records the owner asked to forget. The read holds the
    ledger shared, so an ingest never takes a snapshot halfway through an
    append.
    """
    if not ledger.exists():
        return []
    with ledger.open("rb") as handle:
        fcntl.flock(handle, fcntl.LOCK_SH)
        content = handle.read()
    # Cut before decoding: a write can stop inside a multibyte character.
    lines = content.split(b"\n")[:-1]
    events: list[dict[str, Any]] = []
    for number, line in enumerate(lines, 1):
        if not line:
            continue
        try:
            events.append(json.loads(line.decode("utf-8")))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError(f"{ledger}:{number} is not valid JSON") from error
    return events

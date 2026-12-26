"""Read every add and revoke event of the server's keys, oldest first."""

import fcntl
import json
from pathlib import Path
from typing import Any

from atrium.server.valid_key_event import valid_key_event


def read_key_events(data: Path) -> list[dict[str, Any]]:
    """Return the events of ``keys.jsonl``; an absent file holds none.

    A complete final event remains authoritative without a newline. Refuse
    the entire ledger if any entry is damaged, including a partial revocation.
    """
    path = data / "keys.jsonl"
    try:
        handle = path.open("rb")
    except FileNotFoundError:
        return []
    active: set[str] = set()
    events = []
    with handle:
        fcntl.flock(handle, fcntl.LOCK_SH)
        for number, line in enumerate(handle, 1):
            try:
                event = json.loads(line.decode("utf-8"))
            except (ValueError, RecursionError):
                event = None
            if not valid_key_event(event, active):
                raise ValueError(
                    f"damaged keys.jsonl line {number}. Stop serving, remove that line "
                    "and repeat the key command before restarting."
                )
            if event["event"] == "add":
                active.add(event["name"])
            else:
                active.remove(event["name"])
            events.append(event)
    return events

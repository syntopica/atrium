"""Withdraw one access key."""

from datetime import UTC, datetime
from pathlib import Path

from atrium.forget.append_ledger import append_ledger
from atrium.server.hold_key_lock import hold_key_lock
from atrium.server.read_keys import read_keys


def revoke_key(data: Path, name: str) -> None:
    """Record that the key called ``name`` no longer opens the server.

    Raises:
        ValueError: no active key has that name.
    """
    with hold_key_lock(data):
        if all(k.name != name for k in read_keys(data).values()):
            raise ValueError(f"no active key is named {name!r}")
        event = {"event": "revoke", "name": name, "at": datetime.now(UTC).isoformat()}
        append_ledger(data / "keys.jsonl", [event], validated_tail=True)

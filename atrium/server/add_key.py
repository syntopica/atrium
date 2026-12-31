"""Create one access key."""

import secrets
from datetime import UTC, datetime
from pathlib import Path

from atrium.forget.append_ledger import append_ledger
from atrium.server.hold_key_lock import hold_key_lock
from atrium.server.key_digest import key_digest
from atrium.server.read_key_events import read_key_events
from atrium.server.read_keys import read_keys


def add_key(data: Path, name: str, permissions: frozenset[str], *, source: bool = False) -> str:
    """Record a new key and return it; this is the only time it exists in clear.

    Raises:
        ValueError: a bad name or permission, a name used before, or a second
            source key.
    """
    # The name is printed and logged, so no control characters.
    if not name.strip() or not name.isprintable() or len(name) > 64:  # noqa: PLR2004 -- a label
        raise ValueError("a key name is 1 to 64 printable characters")
    if not permissions or not permissions <= {"read", "remember", "feedback", "sync"}:
        raise ValueError("permissions must be one or more of read, remember, feedback and sync")
    if "feedback" in permissions and "read" not in permissions:
        raise ValueError("feedback requires the read permission")
    if source and "sync" not in permissions:
        raise ValueError("the source key needs the sync permission")
    key = "atrium_" + secrets.token_urlsafe(32)
    with hold_key_lock(data):
        if any(e["event"] == "add" and e["name"] == name for e in read_key_events(data)):
            raise ValueError(f"the key name {name!r} was already used")
        if source and any(k.source for k in read_keys(data).values()):
            raise ValueError("there is already an active source key; revoke it first")
        event = {
            "event": "add",
            "key_id": secrets.token_hex(4),
            "name": name,
            # Older servers reject the entire ledger on an unknown permission.
            "permissions": sorted(permissions - {"feedback"}),
            "source": source,
            "created": datetime.now(UTC).date().isoformat(),
            "digest": key_digest(key),
        }
        if "feedback" in permissions:
            event["allow_feedback_v1"] = True
        append_ledger(data / "keys.jsonl", [event], validated_tail=True)
        (data / "keys.jsonl").chmod(0o600)
    return key

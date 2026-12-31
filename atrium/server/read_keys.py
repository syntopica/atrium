"""The keys that open the server now."""

from pathlib import Path

from atrium.server.access_key import AccessKey
from atrium.server.read_key_events import read_key_events


def read_keys(data: Path) -> dict[str, AccessKey]:
    """Return the active keys by digest, in the order they were added."""
    active: dict[str, AccessKey] = {}
    for event in read_key_events(data):
        if event["event"] == "add":
            permissions = frozenset(event["permissions"])
            if event.get("allow_feedback_v1", False):
                permissions |= {"feedback"}
            active[event["digest"]] = AccessKey(
                key_id=event["key_id"],
                name=event["name"],
                permissions=permissions,
                source=event["source"],
                created=event["created"],
            )
        else:
            active = {d: k for d, k in active.items() if k.name != event["name"]}
    return active

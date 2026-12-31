"""Recognize complete access-key events before replay."""

import re
from typing import Any


def valid_key_event(event: Any, active: set[str]) -> bool:
    """Reject malformed entries and revocations that would silently do nothing."""
    if not isinstance(event, dict):
        return False
    name = event.get("name")
    if not isinstance(name, str) or not name.strip() or not name.isprintable():
        return False
    if event.get("event") == "revoke":
        return name in active and isinstance(event.get("at"), str) and bool(event["at"])
    permissions = event.get("permissions")
    feedback = event.get("allow_feedback_v1", False)
    return (
        event.get("event") == "add"
        and name not in active
        and isinstance(event.get("key_id"), str)
        and re.fullmatch("[0-9a-f]{8}", event["key_id"]) is not None
        and isinstance(event.get("digest"), str)
        and re.fullmatch("[0-9a-f]{64}", event["digest"]) is not None
        and isinstance(event.get("created"), str)
        and isinstance(event.get("source"), bool)
        and isinstance(permissions, list)
        and bool(permissions)
        and all(p in ("read", "remember", "sync") for p in permissions)
        and isinstance(feedback, bool)
        and (not feedback or "read" in permissions)
        and (not event["source"] or "sync" in permissions)
    )

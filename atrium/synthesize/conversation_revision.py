"""The archive's hash of one conversation's current content."""

from typing import Any


def conversation_revision(conversation: dict[str, Any]) -> str:
    """Return ``provenance.contentSha256``, or "" for a conversation without one."""
    return (conversation.get("provenance") or {}).get("contentSha256") or ""

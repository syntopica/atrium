"""Why one delivered conversation cannot be told apart from another."""

from collections.abc import Container
from typing import Any


def conversation_refusal(conversation: dict[str, Any], delivered: Container[str]) -> str | None:
    """Return the refusal, or ``None``.

    Rows are replaced by conversation id alone, so a repeated id lets one copy
    stand in for a missing conversation, and ``synthesis`` belongs to its own
    ingest.
    """
    conversation_id = conversation["id"]
    if conversation_id in delivered:
        return f"conversation {conversation_id} was delivered twice"
    if str(conversation_id).startswith("synthesis/") or conversation.get("source") == "synthesis":
        return f"conversation {conversation_id} uses the reserved synthesis namespace"
    return None

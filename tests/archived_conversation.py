"""One conversation as the archive export writes it."""

from long_summary import LONG


def archived_conversation(conversation_id, text=LONG, source="pi", workspace="/Users/u/p/proj"):
    return {
        "id": conversation_id,
        "source": source,
        "workspace": workspace,
        "startedAt": "2026-10-01T00:00:00Z",
        "provenance": {"contentSha256": f"sha-{conversation_id}-{len(text)}"},
        "events": [{"id": "e1", "kind": "message", "role": "assistant", "text": text}]
        if text
        else [],
    }

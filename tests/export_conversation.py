"""One archived conversation of the export tests."""

from long_summary import LONG
from server_memory import PROJECT as WORKSPACE


def export_conversation(conversation_id, source="pi", workspace=WORKSPACE):
    return {
        "id": conversation_id,
        "source": source,
        "workspace": workspace,
        "startedAt": "2026-10-01T00:00:00Z",
        "provenance": {"contentSha256": f"sha-{conversation_id}"},
        "events": [{"id": "e1", "kind": "message", "role": "assistant", "text": LONG}],
    }

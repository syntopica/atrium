"""One synthesis record as the registry holds it."""

from long_summary import LONG
from server_memory import job_key as _key


def synthesis_export_record(conversation_id, episode="ep-1", model="codex-cli-default", **output):
    return {
        "job_key": _key(f"{conversation_id}-{episode}-{model}"),
        "conversation_id": conversation_id,
        "episode_id": f"{conversation_id}-{episode}",
        "model_requested": model,
        "authored_at": "2026-10-01T00:00:00Z",
        "output": {"title": "Title", "summary": LONG, "facts": [], "open_ends": [], **output},
    }

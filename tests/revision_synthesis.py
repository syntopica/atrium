"""One synthesis record of a conversation."""

from long_summary import LONG


def revision_synthesis(conversation_id, episode="ep-1"):
    return {
        "job_key": f"job-{conversation_id}-{episode}",
        "conversation_id": conversation_id,
        "episode_id": f"{conversation_id}-{episode}",
        "model_requested": "codex-cli-default",
        "authored_at": "2026-10-01T00:00:00Z",
        "output": {"title": "Title", "summary": LONG, "facts": [], "open_ends": []},
    }

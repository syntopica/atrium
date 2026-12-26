"""One synthesis record of a scribe conversation."""

from long_summary import LONG as SUMMARY


def scribe_synthesis(conversation_id):
    return {
        "job_key": f"job-{conversation_id[:12]}",
        "conversation_id": conversation_id,
        "episode_id": f"{conversation_id[:12]}-ep",
        "model_requested": "codex-cli-default",
        "authored_at": "2026-10-01T00:00:00Z",
        "output": {"title": "Title", "summary": SUMMARY, "facts": [], "open_ends": []},
    }

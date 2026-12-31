"""Report immutable retry conflicts independently."""

from pathlib import Path
from typing import Any

from atrium.feedback.feedback_conflict_error import FeedbackConflictError
from atrium.feedback.save_feedback import save_feedback


def publish_judgment(directory: Path, event: dict[str, Any]) -> str:
    """Keep earlier observations on conflicting retries."""
    try:
        return save_feedback(directory, event)
    except FeedbackConflictError:
        return "conflict"

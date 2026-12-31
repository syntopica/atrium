"""Observe citations from local hook identifiers only."""

import contextlib
import os
import sys
from pathlib import Path

from atrium.feedback.citation_batch import citation_batch
from atrium.feedback.feedback_directory import feedback_directory
from atrium.feedback.find_request import find_request
from atrium.feedback.judgment import judgment
from atrium.feedback.save_feedback import save_feedback
from atrium.state.state_directory import state_directory


def cited() -> int:
    """Ignore unavailable, expired and invalid references independently."""
    configured = os.environ.get("ATRIUM_FEEDBACK_DIR")
    if not configured or os.environ.get("ATRIUM_OBSERVE_CITATIONS") != "1":
        return 0
    with contextlib.suppress(OSError, ValueError, TypeError, RuntimeError):
        state = state_directory()
        if Path(configured).is_symlink():
            return 0
        requests = {}
        for item in citation_batch(sys.stdin.buffer):
            with contextlib.suppress(ValueError, TypeError, KeyError):
                request_id = item["request_id"]
                if request_id not in requests:
                    requests[request_id] = find_request(state, request_id)
                request = requests[request_id]
                event = judgment(request, "cited", item["record_id"], observation=True)
                directory = feedback_directory(configured, state) / "citations"
                if not directory.is_symlink():
                    save_feedback(feedback_directory(str(directory), state), event)
    return 0

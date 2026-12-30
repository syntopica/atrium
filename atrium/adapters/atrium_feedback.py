"""Local stdio feedback on a logged context response."""

import os
from typing import Literal

from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from atrium.adapters.mcp_app import MCP
from atrium.feedback.feedback_conflict_error import FeedbackConflictError
from atrium.feedback.feedback_directory import feedback_directory
from atrium.feedback.find_request import find_request
from atrium.feedback.judgment import judgment
from atrium.feedback.save_feedback import save_feedback
from atrium.state.state_directory import state_directory


@MCP.tool(
    annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True)
)
def atrium_feedback(
    request_id: str,
    rating: Literal["helpful", "irrelevant", "outdated", "missing"],
    record_id: str | None = None,
) -> dict[str, str]:
    """Rate one returned atrium_context record or report missing evidence without a record ID.

    Requires local opt-in. Outdated flags a suspected issue for review.
    """
    configured = os.environ.get("ATRIUM_FEEDBACK_DIR")
    if not configured:
        raise ToolError("Local feedback is disabled")
    try:
        state = state_directory()
        request = find_request(state, request_id)
        event = judgment(request, rating, record_id)
    except ValueError:
        raise ToolError("Invalid or expired feedback request or target") from None
    except OSError:
        raise ToolError("Context log unavailable") from None
    try:
        directory = feedback_directory(configured, state)
        return {"status": save_feedback(directory, event)}
    except FeedbackConflictError:
        raise ToolError("Feedback conflict with an existing rating") from None
    except (OSError, ValueError, RuntimeError):
        raise ToolError("Feedback destination unavailable") from None

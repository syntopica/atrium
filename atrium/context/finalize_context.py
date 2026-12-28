"""Complete response warnings after all retrieval passes have finished."""

from typing import Any

from atrium.context.incomplete_retrieval import incomplete_retrieval
from atrium.context.routine_warnings import ROUTINE_WARNINGS


def finalize_context(response: dict[str, Any]) -> dict[str, Any]:
    """Make empty, bounded, and degraded outcomes explicit."""
    if any(step["candidates"] == step["candidate_limit"] for step in response["steps"]):
        response["truncated"] = True
        response["warnings"].append("retrieval_candidate_limit_reached")
    if response["index_status"] == "empty":
        response["warnings"].append("index_empty")
    if (
        not response["evidence"]
        and response["index_status"] != "unavailable"
        and "abstained" not in response
        and not incomplete_retrieval(response)
    ):
        response["warnings"].append("no_matches")
    response["degraded"] = any(warning not in ROUTINE_WARNINGS for warning in response["warnings"])
    return response

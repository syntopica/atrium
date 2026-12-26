"""Keep a completed population's timing even if later steps never run."""

from typing import Any

from atrium.context.context_deadline_error import ContextDeadlineError


def record_pass(
    response: dict[str, Any], name: str, candidates: int, elapsed: int, deadline: float | None
) -> None:
    """Save partial progress before checking the request budget."""
    response["steps"].append(
        {
            "pass": name,
            "candidates": candidates,
            "candidate_limit": response["limit"] * 4,
            "ms": elapsed,
        }
    )
    ContextDeadlineError.check(deadline)

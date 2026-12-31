"""Construct a review-only proposal from matched successful and failed trials."""

from benchmarks.capabilities.attempt import Attempt
from benchmarks.inspector.passage import Passage


def proposal(
    trials: tuple[Attempt, ...], admitted: set[Passage], project: str, condition: str
) -> tuple[Attempt, Attempt] | None:
    """Require one unambiguous success and a distinct failed alternative."""
    pair_size = 2
    eligible = [
        t
        for t in trials
        if t.origin in {"user", "assistant"}
        and t.reviewed is True
        and t.citation in admitted
        and (t.project, t.condition) == (project, condition)
    ]
    if not project.strip() or not condition.strip() or len(eligible) != pair_size:
        return None
    good, bad = sorted(eligible, key=lambda t: not t.passed)
    if (
        good.passed is not True
        or bad.passed is not False
        or good.citation == bad.citation
        or good.action == bad.action
    ):
        return None
    if (
        not good.action.strip()
        or not bad.action.strip()
        or not good.check.strip()
        or good.check != bad.check
    ):
        return None
    return good, bad

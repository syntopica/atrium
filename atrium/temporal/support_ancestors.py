"""Restrict a replay to possible support paths for one observed claim."""

from atrium.temporal.evidence import Evidence
from atrium.temporal.passage import Passage


def support_ancestors(visible: dict[Passage, Evidence], target: Passage) -> dict[Passage, Evidence]:
    """Retain every alternative, even when a different one wins at the final instant."""
    pending = [target]
    selected = {}
    while pending:
        key = pending.pop()
        if key in selected or key not in visible:
            continue
        selected[key] = visible[key]
        for group in visible[key].alternatives:
            pending.extend(group)
    return selected

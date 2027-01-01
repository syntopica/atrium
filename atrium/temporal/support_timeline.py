"""Replay the selected claim across reviewed boundaries using the admitted inventory."""

from typing import Any

from atrium.temporal.change_points import change_points
from atrium.temporal.correction import Correction
from atrium.temporal.evidence import Evidence
from atrium.temporal.passage import Passage
from atrium.temporal.proof_graph import proof_graph
from atrium.temporal.snapshot import snapshot
from atrium.temporal.support_ancestors import support_ancestors
from atrium.temporal.timeline_window import TimelineWindow


def support_timeline(
    rows: tuple[Evidence, ...],
    corrections: tuple[Correction, ...],
    keys: dict[str, Passage],
    label: str,
    window: TimelineWindow,
) -> list[dict[str, Any]]:
    """Emit the first state and subsequent changes of state or direct source set."""
    visible = {r.passage: r for r in rows if r.observed is not None and r.observed <= window.known}
    target = keys.get(label)
    if target is None or target not in visible:
        return []
    row = visible[target]
    start = row.observed if window.axis == "known" else row.effective
    if start is None:
        return []
    selected = support_ancestors(visible, target)
    rows = tuple(selected.values())
    corrections = tuple(c for c in corrections if c.target in selected)
    events = []
    previous = None
    for at in change_points(rows, corrections, window, start):
        witnesses: dict[Passage, frozenset[Passage]] = {}
        states = snapshot(
            rows,
            corrections,
            effective_at=at if window.axis == "effective" else window.effective,
            known_at=at if window.axis == "known" else window.known,
            witnesses=witnesses,
        )
        graph = proof_graph(keys, label, witnesses) or {}
        sources = sorted(name for name, parents in graph.items() if not parents)
        current = (states[target], sources)
        if current != previous:
            events.append({"at": at.isoformat(), "state": states[target], "sources": sources})
            previous = current
    return events

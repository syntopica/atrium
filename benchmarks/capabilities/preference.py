"""Resolve an explicitly reviewed exception at a particular instant."""

from datetime import datetime

from benchmarks.inspector.passage import Passage
from benchmarks.temporal.evidence import Evidence
from benchmarks.temporal.snapshot import snapshot


def preference(
    rows: tuple[Evidence, ...], scopes: dict[Passage, str], project: str, at: datetime
) -> Passage | None:
    """Prefer one active exact scope, fail closed on ambiguity or an unresolved exception."""
    if not project.strip() or project == "*":
        return None
    states = snapshot(rows, (), effective_at=at, known_at=at)
    for scope in (project, "*"):
        keys = [
            key
            for key, state in states.items()
            if scopes.get(key) == scope and state != "unsupported"
        ]
        if keys:
            return keys[0] if len(keys) == 1 and states[keys[0]] == "supported" else None
    return None

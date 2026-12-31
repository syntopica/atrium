"""Propagate exact support without allowing cycles to prove themselves."""

from benchmarks.inspector.passage import Passage
from benchmarks.temporal.evidence import Evidence


def resolve_support(
    visible: dict[Passage, Evidence], unavailable: set[Passage]
) -> dict[Passage, str]:
    """Resolve proofs to a fixed point, leaving missing revisions and ungrounded cycles unknown."""
    status = dict.fromkeys(unavailable, "unsupported")
    pending = dict(visible)
    for key, row in visible.items():
        if key in unavailable or not row.alternatives:
            status.setdefault(key, "supported")
            del pending[key]
    while pending:
        resolved = {}
        for key, row in pending.items():
            if any(
                all(status.get(source) == "supported" for source in group)
                for group in row.alternatives
            ):
                resolved[key] = "supported"
            elif all(
                any(status.get(source) == "unsupported" for source in group)
                for group in row.alternatives
            ):
                resolved[key] = "unsupported"
        if not resolved:
            break
        status.update(resolved)
        for key in resolved:
            del pending[key]
    return {key: status.get(key, "unknown") for key in visible}

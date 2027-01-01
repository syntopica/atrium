"""Propagate exact support without allowing cycles to prove themselves."""

from atrium.temporal.evidence import Evidence
from atrium.temporal.passage import Passage


def resolve_support(
    visible: dict[Passage, Evidence],
    unavailable: set[Passage],
    *,
    witnesses: dict[Passage, frozenset[Passage]] | None = None,
) -> dict[Passage, str]:
    """Resolve proofs to a fixed point, leaving missing revisions and ungrounded cycles unknown."""
    status = dict.fromkeys(unavailable, "unsupported")
    pending = dict(visible)
    for key, row in visible.items():
        if key in unavailable or not row.alternatives:
            status.setdefault(key, "supported")
            if witnesses is not None and key not in unavailable:
                witnesses[key] = frozenset()
            del pending[key]
    while pending:
        resolved = {}
        for key, row in pending.items():
            proof = next(
                (
                    group
                    for group in row.alternatives
                    if all(status.get(source) == "supported" for source in group)
                ),
                None,
            )
            if proof is not None:
                if witnesses is not None:
                    witnesses[key] = proof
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

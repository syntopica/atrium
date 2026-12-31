"""Replay a ranked list of reviewed passage references before the result cut."""

from collections.abc import Iterable, Mapping

from benchmarks.inspector.passage import Passage


def admit_candidates(
    ranked: Iterable[Passage], states: Mapping[Passage, str], limit: int
) -> list[Passage]:
    """Fail closed for unknown and missing references, preserving the original order."""
    if type(limit) is not int or limit < 1:
        raise ValueError("Invalid limit")
    admitted: list[Passage] = []
    for key in ranked:
        if states.get(key) == "supported" and key not in admitted:
            admitted.append(key)
            if len(admitted) == limit:
                break
    return admitted

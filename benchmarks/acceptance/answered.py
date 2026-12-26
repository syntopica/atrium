"""Match a labeled source in the first eight evidence rows."""

from benchmarks.memory_compare.source_identity import source_identity


def answered(evidence: list[dict], conversation_id: str) -> bool:
    """Use the same synthesis normalization as the source-level memory comparison."""
    return any(
        source_identity(value) == conversation_id
        for item in evidence[:8]
        for value in (item.get("conversation_id"), item.get("note_path"))
        if isinstance(value, str)
    )

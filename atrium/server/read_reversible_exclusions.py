"""The excluded conversations that the source may still take back."""

from pathlib import Path

from atrium.erase.erased_conversations_file import erased_conversations_file


def read_reversible_exclusions(data: Path) -> frozenset[str]:
    """Return the excluded ids the source did not mark as erased.

    A list from a client that does not mark erasures has none: each of its ids
    may be one, and an erasure must be honoured.
    """
    path = erased_conversations_file(data)
    lines = path.read_text(encoding="utf-8").split("\n") if path.exists() else []
    if "#erasures-listed" not in lines:
        return frozenset()
    erased = {line.removeprefix("#erased ") for line in lines if line.startswith("#erased ")}
    return frozenset(line for line in lines if line and not line.startswith("#")) - erased

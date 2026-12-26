"""Resolve the actual updates from Git's pre-push protocol."""

import re
from collections.abc import Iterable, Iterator


def push_ranges(lines: Iterable[str]) -> Iterator[str]:
    """Scan all reachable history on creation, skipping only deleted refs."""
    for line in lines:
        _, tip, _, old = line.split()
        if not all(re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", oid) for oid in (tip, old)):
            raise ValueError("Invalid pre-push object ID.")
        if tip.strip("0"):
            yield f"{old}..{tip}" if old.strip("0") else tip

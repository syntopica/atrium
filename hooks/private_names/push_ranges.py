"""Resolve the actual updates from Git's pre-push protocol."""

import re
from collections.abc import Iterable, Iterator

from hooks.private_names.published_objects import published_objects


def push_ranges(lines: Iterable[str], url: str = "") -> Iterator[list[str]]:
    """Scan what a new ref adds to the destination, or all its history when that is unknown."""
    for line in lines:
        _, tip, _, old = line.split()
        if not all(re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", oid) for oid in (tip, old)):
            raise ValueError("Invalid pre-push object ID.")
        if tip.strip("0"):
            yield [f"{old}..{tip}"] if old.strip("0") else [tip, "--not", *published_objects(url)]

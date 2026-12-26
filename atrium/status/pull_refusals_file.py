"""Where the pages that could not be fast-forwarded are recorded."""

from pathlib import Path


def pull_refusals_file(stamp: Path) -> Path:
    """Return ``pull-refusals.json`` beside ``stamp``."""
    return stamp.parent / "pull-refusals.json"

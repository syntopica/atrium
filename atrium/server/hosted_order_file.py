"""Where the server keeps the order in which it noted hosted memories."""

from pathlib import Path


def hosted_order_file(data: Path) -> Path:
    """Return ``hosted.jsonl``: one job key a line, and the line number is its sequence."""
    return data / "hosted.jsonl"

"""Bound a citation to the preceding statement in the same paragraph."""

import re


def citation_prefix(text: str, start: int) -> str:
    """Keep offsets stable across soft wraps without joining list entries."""
    max_chars, max_wraps = 400, 3
    window = text[max(0, start - max_chars - 1) : start]
    parts = re.split(r"(?<=[.!?])\s+|\n[ \t]*\n|\n(?= {0,3}[-*+] )", window)
    if len(parts[-1]) > max_chars or parts[-1].count("\n") > max_wraps:
        return ""
    return re.sub(r"^ {0,3}(?:[-*+] +)?", "", parts[-1])

"""Recognize the two revision formats used by the index."""

import re


def valid_revision(value: object) -> bool:
    """Accept a synthesis job key or a full source digest."""
    return isinstance(value, str) and re.fullmatch("(?:[0-9a-f]{32}){1,2}", value) is not None

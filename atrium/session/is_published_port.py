"""Tell a published port from a password."""

import re


def is_published_port(value: str) -> bool:
    """Whether the value is ``port``, ``port:port`` or ``address:port:port``."""
    port = r"(?:\d{1,3}(?:\.\d{1,3}){3}:)?\d{1,5}(?::\d{1,5})?"
    return re.fullmatch(port, value) is not None

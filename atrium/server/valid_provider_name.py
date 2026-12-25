"""Whether a value may name a page provider."""

import re


def valid_provider_name(value: object) -> bool:
    """Accept a short plain folder name other than the one of the records."""
    if not isinstance(value, str) or value == "synthesis":
        return False
    return re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value) is not None

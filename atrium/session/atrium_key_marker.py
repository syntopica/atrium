"""Replace an ``atrium_`` run only when it has the length and capital of a server key."""

import re


def atrium_key_marker(match: re.Match[str]) -> str:
    """Return the marker for a key, or the run unchanged for a snake_case name."""
    # Redacting when in doubt. The capital spares snake_case names; a random key lacks one
    # 1 in 10^10.
    body = match[0].removeprefix("atrium_")
    is_key = len(body) >= 43 and body != body.lower()  # noqa: PLR2004 -- 32 bytes in base64
    return "[REDACTED:token]" if is_key else match[0]

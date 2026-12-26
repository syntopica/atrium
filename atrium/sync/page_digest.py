"""One identity for the origin mark and the exact bytes that the server stores."""

import hashlib


def page_digest(role: str, content: bytes) -> str:
    """Distinguish third-party material from a note even when their text is identical."""
    return hashlib.sha256(role.encode() + b"\0" + content).hexdigest()

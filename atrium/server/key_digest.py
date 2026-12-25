"""The stored form of an access key."""

import hashlib


def key_digest(key: str) -> str:
    """Return the SHA-256 of ``key`` in hex.

    A key carries 256 random bits, so a plain hash is enough: there is nothing
    to guess that a slow password hash would protect.
    """
    return hashlib.sha256(key.encode("utf-8")).hexdigest()

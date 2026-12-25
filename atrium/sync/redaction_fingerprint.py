"""A value that changes when the redacting code does."""

import hashlib

from atrium.sync.redaction_sources import redaction_sources


def redaction_fingerprint() -> str:
    """Hash those sources, so nobody has to remember to raise a version number."""
    digest = hashlib.sha256()
    for source in redaction_sources():
        digest.update(source.name.encode() + b"\0" + source.read_bytes())
    return digest.hexdigest()

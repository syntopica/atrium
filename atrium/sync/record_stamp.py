"""What tells, without opening a record, that its digest still holds."""

import hashlib
import os


def record_stamp(status: os.stat_result, project: str | None, fingerprint: str) -> str:
    """Cover the file's size and mtime, the project and the redacting code."""
    covered = f"{status.st_size}:{status.st_mtime_ns}:{fingerprint}:{project!r}"
    return hashlib.sha256(covered.encode("utf-8", "backslashreplace")).hexdigest()[:32]

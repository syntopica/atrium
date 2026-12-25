"""The whole lines of a ledger another process may be appending to."""

import fcntl
from pathlib import Path


def read_complete_lines(ledger: Path) -> bytes:
    """Return the file up to its last newline; an absent ledger is empty.

    Read under the shared lock appends exclude, and without the tail a crash cut
    short, as every local reader skips it.
    """
    if not ledger.exists():
        return b""
    with ledger.open("rb") as handle:
        fcntl.flock(handle, fcntl.LOCK_SH)
        content = handle.read()
    return content[: content.rfind(b"\n") + 1]

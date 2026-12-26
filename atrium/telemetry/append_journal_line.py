"""Local service timings, separate from the synced query log."""

import json
import os
import stat
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def append_journal_line(state: Path, fields: dict[str, Any]) -> None:
    """Append one bounded record. Ignore failures on a read-only or full volume."""
    now = datetime.now(UTC)
    line = (json.dumps({"ts": now.isoformat(), **fields}, separators=(",", ":")) + "\n").encode()
    max_line_size = 1024
    if len(line) > max_line_size:
        return
    folder = state / "context-steps"
    path = folder / f"{now.date()}.jsonl"
    try:
        folder.mkdir(mode=0o700, exist_ok=True)
        if folder.is_symlink() or folder.stat().st_mode & 0o077:
            return
        flags = os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
        try:
            fd = os.open(path, flags | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            fd = os.open(path, flags)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & 0o077:
                return
            if info.st_size + len(line) <= 16 * 1024 * 1024:
                os.write(fd, line)
            if info.st_size == 0:
                for old in sorted(folder.glob("[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].jsonl"))[
                    :-14
                ]:
                    if old < path and not old.is_symlink() and old.is_file():
                        old.unlink(missing_ok=True)
        finally:
            os.close(fd)
    except OSError:
        return

"""The synced scratch file a record is published from."""

import json
import os
import threading
from pathlib import Path
from typing import Any


def write_record_temporary(path: Path, record: dict[str, Any]) -> Path:
    """Write ``record`` beside ``path`` with mode 0600 and fsync it.

    The name carries the thread id as well as the pid: a pass runs its
    conversations in a thread pool, so a pid alone lets two threads share one
    scratch file and interleave their writes.
    """
    temporary = path.with_suffix(f".tmp-{os.getpid()}-{threading.get_ident()}")
    with temporary.open("w", encoding="utf-8") as handle:
        temporary.chmod(0o600)
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True, indent=1))
        handle.flush()
        os.fsync(handle.fileno())
    return temporary

"""Serialize recovery of a damaged record across competing writers."""

import fcntl
import os
from pathlib import Path

from atrium.synthesize.valid_record_json import valid_record_json


def repair_record(path: Path, temporary: Path) -> None:
    """Recheck under a stable directory lock so a second repair cannot replace the first."""
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        if not valid_record_json(path):
            temporary.replace(path)
    finally:
        os.close(directory)

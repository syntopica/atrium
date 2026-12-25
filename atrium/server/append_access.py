"""Append to the access log of a server folder."""

import json
import logging
import os
from dataclasses import asdict
from pathlib import Path

from atrium.server.access_entry import AccessEntry


def append_access(data: Path, entry: AccessEntry) -> None:
    """Write ``entry`` to the file of its month; a failure costs the line only."""
    line = json.dumps(asdict(entry)) + "\n"
    try:
        path = data / f"access-{entry.at[:7]}.jsonl"
        descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(descriptor, line.encode())
        finally:
            os.close(descriptor)
    except OSError as error:
        logging.getLogger(__name__).error("access log failed: %s", type(error).__name__)

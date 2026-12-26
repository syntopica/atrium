"""Read one stored record without hiding an I/O failure."""

import json
from pathlib import Path
from typing import Any

from atrium.server.valid_record import valid_record
from atrium.sync.exported_record import ExportedRecord


def read_server_record(path: Path) -> dict[str, Any] | None:
    """Return None only for a damaged record, never for a failed read."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, RecursionError):
        return None
    if isinstance(record, dict) and valid_record(
        ExportedRecord(path.stem, record, record.get("workspace"))
    ):
        return record
    return None

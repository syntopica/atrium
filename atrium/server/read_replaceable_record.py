"""Read the record a delivery would replace, refusing to guess at an unreadable one."""

import json
from pathlib import Path
from typing import Any


def read_replaceable_record(path: Path) -> dict[str, Any] | None:
    """Return the record, or ``None`` when it is absent or a write was cut short.

    Any other error raises: taking an unreadable file for an absent one would
    replace a memory this key may not replace.
    """
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None
    return record if isinstance(record, dict) else None

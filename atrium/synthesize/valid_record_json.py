"""Detect interrupted record writes without treating access errors as damage."""

import json
from pathlib import Path


def valid_record_json(path: Path) -> bool:
    """Keep every complete JSON value immutable, regardless of record version."""
    try:
        json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    return True

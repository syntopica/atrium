"""Normalize list fields stored by older synthesis writers."""

import json


def output_items(raw: object) -> list[str]:
    """Read one sentence, a list, or a list encoded once inside a JSON string."""
    if isinstance(raw, str):
        if not raw.lstrip().startswith("["):
            return [raw]
        try:
            decoded = json.loads(raw)
        except (ValueError, RecursionError):
            return [raw]
        if not isinstance(decoded, list):
            return [raw]
        raw = decoded
    return [item for item in raw if isinstance(item, str)] if isinstance(raw, list) else []

"""Read a bounded private inventory without logging any input."""

import json
from typing import Any, TextIO

from atrium.feedback.unique_fields import unique_fields


def read_inventory(stream: TextIO) -> dict[str, Any]:
    """Require a complete review envelope before opening the index."""
    limit = 262144
    raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError
    data = json.loads(raw, object_pairs_hook=unique_fields)
    maximum = 256
    if (
        not isinstance(data, dict)
        or set(data) != {"effective_at", "known_at", "entries", "corrections", "proposal"}
        or not isinstance(data["entries"], dict)
        or not 1 <= len(data["entries"]) <= maximum
        or not isinstance(data["corrections"], list)
        or len(data["corrections"]) > maximum
    ):
        raise ValueError
    return data

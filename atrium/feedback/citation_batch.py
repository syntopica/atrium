"""Bound the optional recorder's input before parsing local references."""

import json
from typing import BinaryIO

from atrium.feedback.unique_fields import unique_fields


def citation_batch(stream: BinaryIO) -> list[dict[str, str]]:
    """Accept only ID pairs and reject oversized or ambiguous input."""
    limit = 8192
    data = stream.read(limit + 1)
    if len(data) > limit:
        return []
    items = json.loads(data, object_pairs_hook=unique_fields)
    maximum = 50
    if not isinstance(items, list) or not 1 <= len(items) <= maximum:
        return []
    return [
        item
        for item in items
        if isinstance(item, dict) and set(item) == {"request_id", "record_id"}
    ]

"""Decode the common envelope for curated reviews."""

import json
from typing import Any

from atrium.feedback.unique_fields import unique_fields


def review_document(text: str) -> dict[str, Any]:
    """Accept only a complete review with a usable topic selector."""
    data = json.loads(text, object_pairs_hook=unique_fields)
    if (
        not isinstance(data, dict)
        or set(data) != {"kind", "topic", "entries"}
        or data["kind"] not in ("procedure", "preference")
        or not isinstance(data["topic"], str)
        or not data["topic"].strip()
        or not isinstance(data["entries"], list)
    ):
        raise ValueError
    return data

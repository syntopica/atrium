"""Read one field of a JSON request body."""

import json
from typing import Any

from atrium.server.invalid_request_error import InvalidRequestError


def read_field(body: bytes, name: str, kind: type, limit: int | None = None) -> Any:
    """Return ``body[name]``.

    Raises:
        InvalidRequestError: the body is not a JSON object, or the field is not a
            ``kind`` of at most ``limit`` entries.
    """
    try:
        document = json.loads(body)
    except (ValueError, RecursionError):
        raise InvalidRequestError("the body is not JSON") from None
    value: Any = document.get(name) if isinstance(document, dict) else None
    if not isinstance(value, kind) or (limit is not None and len(document[name]) > limit):
        raise InvalidRequestError(f"{name} is missing, of another type or too long")
    return value

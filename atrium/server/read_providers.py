"""The providers a page list claims to be complete for."""

import json

from atrium.server.invalid_request_error import InvalidRequestError


def read_providers(body: bytes) -> list[str] | None:
    """Return them, or ``None`` from a client that does not send the field.

    Raises:
        InvalidRequestError: the field is not a list of text.
    """
    value = json.loads(body).get("providers")
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(name, str) for name in value):
        raise InvalidRequestError("providers is not a list of names")
    return value

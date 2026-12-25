"""Redact every string of a JSON value."""

from typing import Any

from atrium.session.redact_sensitive_text import redact_sensitive_text


def redact_strings(value: Any) -> Any:
    """Return ``value`` with every string redacted wherever it nests; keys stay."""
    if isinstance(value, str):
        return redact_sensitive_text(value)
    if isinstance(value, list):
        return [redact_strings(item) for item in value]
    if isinstance(value, dict):
        return {key: redact_strings(item) for key, item in value.items()}
    return value

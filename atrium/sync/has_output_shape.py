"""Tell an output whose parts are text from any other shape a model may have written."""

from typing import Any


def has_output_shape(output: dict[str, Any]) -> bool:
    """Title and summary: a string or ``None``. Facts and open ends: also a list of strings."""
    return all(isinstance(output.get(name), str | None) for name in ("title", "summary")) and all(
        isinstance(part, str | None)
        or (isinstance(part, list) and all(isinstance(item, str) for item in part))
        for part in (output.get("facts"), output.get("open_ends"))
    )

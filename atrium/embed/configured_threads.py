"""How many threads one model run may use, when the environment says."""

import os


def configured_threads() -> int | None:
    """Return ``ATRIUM_THREADS``, or None when it is not set.

    Raises:
        ValueError: it is set to anything but a whole number of at least 1.
    """
    value = os.environ.get("ATRIUM_THREADS")
    if value is None:
        return None
    if not value.isdecimal() or int(value) < 1:
        raise ValueError(f"ATRIUM_THREADS must be a whole number of at least 1, got {value!r}")
    return int(value)

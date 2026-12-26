"""When the client of one service request stops waiting."""

import math
import time
from typing import Any


def request_deadline(request: dict[str, Any]) -> float | None:
    """Return the client's deadline as a ``time.monotonic()`` value, or None.

    A client on the same host can include its monotonic deadline. Older
    callers only send a relative timeout, or neither field.
    """
    timeout = request.get("timeout_s")
    if timeout is None:
        return None
    local = time.monotonic() + float(timeout)
    deadline = float(request.get("deadline", local))
    if not math.isfinite(local) or not math.isfinite(deadline):
        raise ValueError("invalid request deadline")
    return min(local, deadline)

"""Answer one computer that asks for the hosted memories after a position."""

import re
from pathlib import Path
from typing import Any

from atrium.server.hosted_since import hosted_since
from atrium.server.invalid_request_error import InvalidRequestError
from atrium.server.receipts import Receipts


def answer_hosted(data: Path, receipts: Receipts, key_id: str, after: str) -> dict[str, Any]:
    """Return ``last`` and ``records``, and note what the key says it has.

    Raises:
        InvalidRequestError: ``after`` is not a whole number from 0.
    """
    if not re.fullmatch(r"[0-9]{1,18}", after):
        raise InvalidRequestError("after is not a whole number")
    last, records = hosted_since(data, int(after))
    # Asking for what follows a position says that all up to it arrived.
    if int(after) <= last:
        receipts.received(key_id, int(after))
    return {"last": last, "records": records}

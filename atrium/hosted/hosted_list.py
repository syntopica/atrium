"""The records of a hosted tool that answers with a list."""

from typing import Any

from atrium.sync.sync_error import SyncError


def hosted_list(answer: Any) -> list[dict[str, Any]]:
    """Return the records; the protocol wraps a list answer in ``{"result": [...]}``.

    Raises:
        SyncError: another shape, or a record without the fields every caller reads.
    """
    records = answer.get("result") if isinstance(answer, dict) else None
    needed = {"record_id", "conversation_id", "authored_at", "text"}
    if not isinstance(records, list) or not all(
        isinstance(item, dict) and needed <= item.keys() for item in records
    ):
        raise SyncError("the server's answer has another shape")
    return records

"""Summarize acknowledgments without reading a memory's content."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from atrium.forget.ledger_events import ledger_events
from atrium.server.hosted_order_file import hosted_order_file
from atrium.server.read_key_events import read_key_events


def sync_progress(data: Path) -> dict[str, Any]:
    """Report the newest sync acknowledgment and how far the fastest computer got."""
    total = len(ledger_events(hosted_order_file(data)))
    position = 0
    last = None
    for event in read_key_events(data):
        if "sync" not in event.get("permissions", []):
            continue
        path = data / "receipts" / (event["key_id"] + ".json")
        if not path.is_file():
            continue
        receipt = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(receipt, dict):
            raise ValueError("invalid sync receipt")
        received = receipt.get("received", 0)
        if type(received) is not int or not 0 <= received <= total:
            raise ValueError("invalid sync receipt position")
        position = max(position, received)
        if stamp := receipt.get("last_sync"):
            moment = datetime.fromisoformat(stamp)
            if last is None or moment > last:
                last = moment
    return {"last_sync": last.isoformat() if last else None, "unacknowledged": total - position}

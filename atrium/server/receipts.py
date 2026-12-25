"""Note when each key was last used."""

import json
import logging
import time
from datetime import UTC, datetime
from pathlib import Path

from atrium.status.publish_json_atomically import publish_json_atomically


class Receipts:
    """Write ``receipts/<key id>.json``, at most once a minute for each key."""

    def __init__(self, data: Path) -> None:
        """Keep the receipts of the server folder ``data``."""
        self.folder = data / "receipts"
        self.written: dict[str, float] = {}

    def record(self, key_id: str) -> None:
        """Set ``last_use`` and keep every other field; never fail the request."""
        now = time.monotonic()
        if now - self.written.get(key_id, -60.0) < 60:  # noqa: PLR2004 -- one minute
            return
        self.written[key_id] = now
        receipt = self.folder / f"{key_id}.json"
        try:
            self.folder.mkdir(mode=0o700, exist_ok=True)
            # A damaged receipt stays as it is: overwriting it would lose fields.
            old = json.loads(receipt.read_text(encoding="utf-8")) if receipt.exists() else {}
            publish_json_atomically(receipt, {**old, "last_use": datetime.now(UTC).isoformat()})
        except (OSError, ValueError, TypeError) as error:
            logging.getLogger(__name__).warning(
                "the receipt of key %s was not written: %s", key_id, type(error).__name__
            )

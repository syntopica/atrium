"""When a key was last used, from its receipt."""

import json
from pathlib import Path


def read_last_use(data: Path, key_id: str) -> str:
    """Return ``last_use`` of ``receipts/<key id>.json``, or ``never`` without one."""
    receipt = data / "receipts" / f"{key_id}.json"
    if not receipt.exists():
        return "never"
    return str(json.loads(receipt.read_text(encoding="utf-8")).get("last_use", "never"))

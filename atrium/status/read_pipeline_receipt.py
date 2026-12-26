"""Read what ``bin/atrium-refresh`` recorded about its last finished pass."""

import json
from pathlib import Path
from typing import Any


def read_pipeline_receipt(stamp: Path) -> dict[str, Any] | None:
    """Return ``finishedAt`` and ``failedStages`` of ``pipeline.json`` beside ``stamp``.

    ``None`` when there is no file; a damaged one reads as a failed ``receipt``.
    """
    try:
        document = json.loads((stamp.parent / "pipeline.json").read_text(encoding="utf-8"))
        failed = [name for name, status in document["stages"].items() if status != 0]
        if document["complete"] is not True and not failed:
            failed = ["receipt"]
        return {"finishedAt": float(document["finished_at"]), "failedStages": failed}
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"finishedAt": 0.0, "failedStages": ["receipt"]}

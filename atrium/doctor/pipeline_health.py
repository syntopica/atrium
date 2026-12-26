"""Whether the last finished refresh passed every stage."""

import time
from pathlib import Path

from atrium.doctor.finding import Finding
from atrium.doctor.refresh_health import STALE_AFTER_SECONDS
from atrium.status.read_pipeline_receipt import read_pipeline_receipt


def pipeline_health(stamp: Path, now: float | None = None) -> Finding:
    """Read the receipt beside ``stamp``: single ingests move the stamp, not this.

    No receipt is no finding: an instance may run the stages with its own job.
    """
    receipt = read_pipeline_receipt(stamp)
    if receipt is None:
        return Finding("pipeline", "ok", "no refresh pipeline receipt", {}, "pipeline_unrecorded")
    if failed := receipt["failedStages"]:
        summary = f"last refresh failed at: {', '.join(failed)}"
        return Finding("pipeline", "warn", summary, {"failed": failed}, "pipeline_failed")
    age = int((time.time() if now is None else now) - receipt["finishedAt"])
    if age > STALE_AFTER_SECONDS:
        summary = f"last complete refresh pipeline finished {age}s ago"
        return Finding("pipeline", "warn", summary, {"age_seconds": age}, "pipeline_stale")
    return Finding("pipeline", "ok", "every refresh stage passed", {}, "pipeline_complete")

"""Whether every shared repository took its last attempted fast-forward."""

from pathlib import Path

from atrium.doctor.finding import Finding
from atrium.status.read_pull_refusals import read_pull_refusals


def pages_pull_health(stamp: Path) -> Finding:
    """Warn while a refused pull means older pages may be served."""
    refused = read_pull_refusals(stamp)
    if not refused:
        return Finding("pages-pull", "ok", "no refused page pull", {}, "pages_pull_current")
    named = ", ".join(f"{name} ({reason})" for name, reason in sorted(refused.items()))
    summary = f"pages may be out of date, pull refused: {named}"
    return Finding("pages-pull", "warn", summary, {"refused": refused}, "pages_pull_refused")

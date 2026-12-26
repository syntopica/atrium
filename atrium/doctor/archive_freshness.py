"""Whether the canonical archive itself is still being written."""

import time
from pathlib import Path

from atrium.doctor.archive_written_at import archive_written_at
from atrium.doctor.finding import Finding
from atrium.doctor.selected_archive import selected_archive

# Capture writes the archive on every refresh that changes anything -- the v1
# file, or since 2026-11-05 a segment of the active generation -- so that write
# is the age of the newest thing the index could possibly know. An archive older than a day means
# capture has stopped, and every answer from here on describes a world that
# stopped moving -- without saying so.
STALE_AFTER_SECONDS = 7200
BROKEN_AFTER_SECONDS = 86400
CODES = {"ok": "archive_fresh", "warn": "archive_stale", "broken": "archive_dead"}


def archive_freshness(
    archive: Path, now: float | None = None, *, selected_only: bool = False
) -> Finding:
    """Report how long ago the canonical archive was last written."""
    moment = time.time() if now is None else now
    source = selected_archive(archive) if selected_only else archive
    label = "segment archive" if source != archive else "archive"
    if selected_only:
        written = source.stat().st_mtime if source is not None else None
    else:
        written = archive_written_at(archive)
    if written is None:
        return Finding(
            check="archive",
            severity="broken",
            code="archive_missing",
            summary="the canonical archive does not exist",
            detail={"archive": str(archive)},
        )
    age = moment - written
    severity = (
        "broken" if age > BROKEN_AFTER_SECONDS else "warn" if age > STALE_AFTER_SECONDS else "ok"
    )
    return Finding(
        check="archive",
        severity=severity,
        code=CODES[severity],
        summary=f"{label} last written {int(age)}s ago",
        detail={
            "age_seconds": int(age),
            "bytes": archive.stat().st_size if source == archive and archive.exists() else None,
        },
    )

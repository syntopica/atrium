"""Say in an answer that the computers stopped feeding the server."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from atrium.server.sync_progress import sync_progress


def sync_warnings(data: Path) -> list[str]:
    """Return ``hosted_sync_stale`` when the last sync is over three hours old.

    A server that never received a sync is one nobody feeds, not a late one.
    """
    try:
        last = sync_progress(data)["last_sync"]
        if last is None or datetime.now(UTC) - datetime.fromisoformat(last) < timedelta(hours=3):
            return []
    except (OSError, ValueError, TypeError):
        return ["hosted_sync_unknown"]
    return ["hosted_sync_stale"]

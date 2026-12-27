"""Whether the memory server this computer asks first is answering."""

from pathlib import Path

from atrium.doctor.finding import Finding
from atrium.hosted.hosted_recent_episodes import hosted_recent_episodes
from atrium.sync.sync_error import SyncError


def memory_server_health(state: Path) -> Finding | None:
    """Ask it for one episode; ``None`` when this computer has no server.

    A failure is broken without an index here, because nothing else can answer,
    and a warning with one, because this computer answers then.
    """
    try:
        if hosted_recent_episodes(state, "[HOME]/p", 1) is None:
            return None
    except SyncError as error:
        severity = "warn" if (state / "index.sqlite3").exists() else "broken"
        summary = f"the memory server does not answer: {error}"
        return Finding("memory-server", severity, summary, {}, "memory_server_failed")
    summary = "the memory server answers this computer's questions"
    return Finding("memory-server", "ok", summary, {}, "memory_server_answers")

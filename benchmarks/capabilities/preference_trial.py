"""Replay bilingual requests with a global preference and an expiring local exception."""

from datetime import UTC, datetime

from benchmarks.capabilities.preference import preference
from benchmarks.inspector.passage import Passage
from benchmarks.temporal.evidence import Evidence


def preference_trial() -> dict[str, int]:
    """Compare the last matching episode with a reviewed project profile."""
    start = datetime(2026, 5, 1, tzinfo=UTC)
    end = datetime(2026, 6, 1, tzinfo=UTC)
    shared = Passage("default", "a" * 64, 0, 4)
    local = Passage("exception", "b" * 64, 0, 4)
    rows = (Evidence(shared, start, start), Evidence(local, start, start, expires=end))
    scopes = {shared: "*", local: "blue"}
    aliases = {"export format": "format", "formato de exportación": "format"}
    wrong = profile_wrong = total = 0
    for query in ("export format", "formato de exportación"):
        topic = aliases[query]
        for project, when, expected in (
            ("blue", start, local),
            ("red", start, shared),
            ("blue", end, shared),
        ):
            episodes = [row for row in rows if topic == "format"]
            wrong += int(episodes[-1].passage != expected)
            profile_wrong += int(preference(tuple(episodes), scopes, project, when) != expected)
            total += 1
    return {"cases": total, "last_episode_errors": wrong, "scope_errors": profile_wrong}

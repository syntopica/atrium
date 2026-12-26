"""Plan echo forgetting against a materialized segment generation."""

from pathlib import Path
from typing import Any

from atrium.forget.echo_forget_plan import echo_forget_plan
from atrium.forget.materialized_conversations import materialized_conversations
from atrium.forget.segment_snapshot import segment_snapshot
from atrium.state.archive_path import archive_path


def segment_echo_plan(
    index: Path, state: Path, materialized: Path | None, ledger: Path, today: str
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Discard the whole plan if the archive changes generations while scanning."""
    if materialized is None:
        raise ValueError(
            "segment mode requires --materialized FILE from scribe export-materialized"
        )
    archive = archive_path()
    try:
        snapshot = segment_snapshot(archive, state, index)
        conversations = materialized_conversations(materialized, *snapshot)
        plan = echo_forget_plan(state / "synthesis", conversations, ledger, today)
        if snapshot != segment_snapshot(archive, state, index):
            raise ValueError("segment generation changed")
    except (OSError, ValueError, TypeError, AttributeError, KeyError, RecursionError):
        raise ValueError(
            "cannot verify the full segment export or plan echoes; refresh the archive "
            "and supply a fresh scribe export-materialized file"
        ) from None
    return plan

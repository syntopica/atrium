"""Plan the forget pass the command line selected."""

from pathlib import Path
from typing import Any

from atrium.forget.echo_forget_plan import echo_forget_plan
from atrium.forget.forget_plan import forget_plan
from atrium.forget.forget_selection import ForgetSelection
from atrium.forget.segment_echo_plan import segment_echo_plan
from atrium.state.archive_path import archive_path
from atrium.state.segment_mode_enabled import segment_mode_enabled
from atrium.store.index_generation import index_generation
from atrium.synthesize.default_registry import default_registry


def selected_forget_plan(
    index: Path,
    state: Path,
    ledger: Path,
    today: str,
    selection: ForgetSelection,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The echo rule with ``echoes``; else a restore, or the retirement rule."""
    materialized = selection.materialized
    restore = selection.restore
    echoes = selection.echoes
    if materialized is not None and (not echoes or restore is not None):
        raise ValueError("--materialized requires --echoes without --restore")
    if echoes and restore is None:
        archive = archive_path()
        if (
            materialized is not None
            or segment_mode_enabled(archive, state)
            or index_generation(index)
        ):
            return segment_echo_plan(index, state, materialized, ledger, today)
        return echo_forget_plan(default_registry(), archive, ledger, today)
    return forget_plan(index, ledger, restore, today)

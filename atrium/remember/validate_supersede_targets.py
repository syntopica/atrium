"""Check correction targets without competing for the refresh writer's lock."""

from contextlib import closing
from pathlib import Path

from atrium.remember.missing_supersede_targets import missing_supersede_targets
from atrium.store.open_store import open_store


def validate_supersede_targets(index: Path, targets: list[str]) -> None:
    """Reject missing targets before any registry or index write."""
    if not targets:
        return
    try:
        with closing(open_store(index, read_only=True)) as reader:
            missing = missing_supersede_targets(reader, targets)
    except FileNotFoundError:
        missing = sorted(set(targets))
    if missing:
        raise ValueError(f"not a synthesized episode in the index: {', '.join(missing)}")

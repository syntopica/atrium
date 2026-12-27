"""Check correction targets without competing for the refresh writer's lock."""

from contextlib import closing
from pathlib import Path

from atrium.remember.missing_supersede_targets import missing_supersede_targets
from atrium.remember.registry_record_ids import registry_record_ids
from atrium.store.open_store import open_store


def validate_supersede_targets(index: Path, registry: Path, targets: list[str]) -> None:
    """Reject missing targets before any registry or index write.

    A computer without an index reads the registry, which holds every episode
    the index of another computer or of a server can name.
    """
    if not targets:
        return
    try:
        with closing(open_store(index, read_only=True)) as reader:
            missing = missing_supersede_targets(reader, targets)
    except FileNotFoundError:
        missing = sorted(set(targets) - registry_record_ids(registry, targets))
    if missing:
        raise ValueError(f"not a synthesized episode of this memory: {', '.join(missing)}")

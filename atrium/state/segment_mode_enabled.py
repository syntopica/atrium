"""Recognize current segment archives and the legacy opt-in switch."""

import os
from pathlib import Path

from atrium.state.freeze_sentinel_path import freeze_sentinel_path


def segment_mode_enabled(archive: Path, state: Path) -> bool:
    """Current refreshes always publish an inventory and no longer create a switch."""
    if (archive.parent / "segments" / "current-generation.json").is_file():
        return True
    if (state / "segment-inventory.json").exists():
        return True
    override = os.environ.get("ROCKET_AGENTS_CONVERSATION_STATE")
    if override and not Path(override).is_absolute():
        return False
    return freeze_sentinel_path().with_name("segment-mode").is_file()

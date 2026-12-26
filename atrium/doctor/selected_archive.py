"""Choose the archive whose age the instance should report."""

from pathlib import Path

from atrium.doctor.active_generation_segments import active_generation_segments
from atrium.state.segment_mode_enabled import segment_mode_enabled
from atrium.state.state_directory import state_directory


def selected_archive(archive: Path) -> Path | None:
    """Return the active segments directory or the legacy file for a v1 instance."""
    if segment_mode_enabled(archive, state_directory()):
        return active_generation_segments(archive)
    return archive if archive.is_file() else None

"""The only hosted settings file the selected instance may use."""

import os
from pathlib import Path

from atrium.state.state_directory import state_directory


def hosted_configuration(state: Path) -> Path | None:
    """Identify a configured reader without loading credentials or contacting it."""
    path = Path.home() / ".config" / "atrium" / "hosted.json"
    if os.environ.get("ATRIUM_STATE") or not path.is_file():
        return None
    return path if state.resolve() == state_directory({}, Path("/")).resolve() else None

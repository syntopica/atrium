"""Select the data directory and name the source that chose it."""

import os
from collections.abc import Mapping
from pathlib import Path

from atrium.state.find_data_directory import find_data_directory
from atrium.state.read_default_instance import read_default_instance


def resolve_instance(
    environ: Mapping[str, str] | None = None, cwd: Path | None = None, home: Path | None = None
) -> tuple[Path | None, str]:
    """Prefer a caller's selection, then local discovery, then the machine default."""
    env = os.environ if environ is None else environ
    data = env.get("SYNTOPICA_DATA")
    if data:
        return Path(data).expanduser().resolve(), "environment"
    enclosing = find_data_directory(Path.cwd() if cwd is None else cwd)
    if enclosing is not None:
        return enclosing, "working_directory"
    default = read_default_instance(home)
    return default, "default_file" if default else "legacy"

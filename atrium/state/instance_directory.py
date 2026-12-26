"""The syntopica data directory this invocation serves, if there is one."""

from collections.abc import Mapping
from pathlib import Path

from atrium.state.resolve_instance import resolve_instance


def instance_directory(
    environ: Mapping[str, str] | None = None, cwd: Path | None = None, home: Path | None = None
) -> Path | None:
    """Select the instance without requiring callers to unpack its provenance."""
    return resolve_instance(environ, cwd, home)[0]

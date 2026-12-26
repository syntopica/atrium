"""Protect import-time state resolution as well as individual test calls."""

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from isolate_environment import isolate_environment


def pytest_configure(config: pytest.Config) -> None:
    """MCP resolves its index during collection, before fixtures run."""
    home = TemporaryDirectory(prefix="atrium-collection-")
    config.add_cleanup(home.cleanup)
    patch = pytest.MonkeyPatch()
    config.add_cleanup(patch.undo)
    isolate_environment(patch, Path(home.name))

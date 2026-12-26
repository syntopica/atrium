"""Resolve all implicit instance paths under a disposable home."""

from pathlib import Path

import pytest


def isolate_environment(patch: pytest.MonkeyPatch, home: Path) -> None:
    """Hide every inherited override, including the import-time MCP index."""
    patch.setenv("HOME", str(home))
    patch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    for name in ("ATRIUM_STATE", "ATRIUM_INDEX", "SYNTOPICA_DATA"):
        patch.delenv(name, raising=False)
    # Git exports these to its hooks from a linked worktree, and they win over
    # `git -C`: a test's own `git init` and commits then land in this repository.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        patch.delenv(name, raising=False)

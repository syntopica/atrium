"""Resolve all implicit instance paths under a disposable home."""

import os
from pathlib import Path

import pytest

# Read before any test hides the home. Without it a subprocess downloads the ranking model
# again, and the test passes or times out with the speed of the network.
_MODEL_CACHE = os.environ.get("HF_HOME") or str(Path.home() / ".cache" / "huggingface")


def isolate_environment(patch: pytest.MonkeyPatch, home: Path) -> None:
    """Hide every inherited override, including the import-time MCP index."""
    patch.setenv("HOME", str(home))
    patch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    patch.setenv("HF_HOME", _MODEL_CACHE)
    for name in ("ATRIUM_STATE", "ATRIUM_INDEX", "SYNTOPICA_DATA"):
        patch.delenv(name, raising=False)
    # Git exports these to its hooks from a linked worktree, and they win over
    # `git -C`: a test's own `git init` and commits then land in this repository.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        patch.delenv(name, raising=False)

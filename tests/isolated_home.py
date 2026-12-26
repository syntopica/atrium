"""Give each test an independent state and instance configuration."""

from pathlib import Path

import pytest
from isolate_environment import isolate_environment


@pytest.fixture(autouse=True)
def isolated_home(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """Keep the caller's home and the other tests' defaults out of reach."""
    home = tmp_path_factory.mktemp("home")
    isolate_environment(monkeypatch, home)
    return home

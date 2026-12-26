"""Guard against the test suite refreshing real telemetry and refresh stamps."""

import os
from pathlib import Path

import pytest
from isolate_environment import isolate_environment

from atrium.adapters.served_index import INDEX
from atrium.state.archive_path import archive_path
from atrium.state.state_directory import state_directory


def test_import_and_runtime_state_are_disposable(isolated_home):
    assert INDEX.parent.parent.name.startswith("atrium-collection-")
    assert Path.home() == isolated_home
    assert state_directory() == isolated_home / ".atrium"
    assert archive_path().is_relative_to(isolated_home)


def test_a_git_hook_environment_never_reaches_a_test(tmp_path):
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("GIT_DIR", str(tmp_path / "real.git"))
        patch.setenv("GIT_INDEX_FILE", str(tmp_path / "real.git/index"))
        isolate_environment(patch, tmp_path)
        assert not {"GIT_DIR", "GIT_INDEX_FILE"} & set(os.environ)

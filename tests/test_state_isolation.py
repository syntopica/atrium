"""Guard against the test suite refreshing real telemetry and refresh stamps."""

from pathlib import Path

from atrium.adapters.served_index import INDEX
from atrium.state.archive_path import archive_path
from atrium.state.state_directory import state_directory


def test_import_and_runtime_state_are_disposable(isolated_home):
    assert INDEX.parent.parent.name.startswith("atrium-collection-")
    assert Path.home() == isolated_home
    assert state_directory() == isolated_home / ".atrium"
    assert archive_path().is_relative_to(isolated_home)

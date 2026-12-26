"""The `state` fixture: a throwaway Atrium state folder."""

import pytest


@pytest.fixture(name="state")
def atrium_state_fixture(tmp_path, monkeypatch):
    directory = tmp_path / "state"
    monkeypatch.setenv("ATRIUM_STATE", str(directory))
    return directory

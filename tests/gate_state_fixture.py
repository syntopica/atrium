"""Point the state folder of a gate test at its temporary directory."""

import pytest


@pytest.fixture(autouse=True)
def gate_state_fixture(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))

"""The `data` fixture: an empty private server folder."""

import pytest


@pytest.fixture(name="data")
def received_data_fixture(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    (tmp_path / "data").mkdir(mode=0o700)
    return tmp_path / "data"

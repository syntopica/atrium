"""The `computer` fixture: a computer connected to `server`."""

import pytest
from sync_memory import Computer


@pytest.fixture(name="computer")
def sync_computer_fixture(tmp_path, monkeypatch, server):
    one = Computer(tmp_path / "one", monkeypatch)
    one.connect(server)
    return one

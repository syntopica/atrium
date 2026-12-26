"""The `server` fixture: a real server on a local port."""

import pytest
from sync_memory import Server


@pytest.fixture(name="server")
def sync_server_fixture(tmp_path):
    running = Server(tmp_path / "data")
    yield running
    running.stop()

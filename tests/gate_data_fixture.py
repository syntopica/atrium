"""The `data` fixture: an initialised server folder."""

import pytest
from gate_settings import SETTINGS

from atrium.server.init_server import init_server


@pytest.fixture(name="data")
def gate_data_fixture(tmp_path):
    init_server(tmp_path / "data", SETTINGS)
    return tmp_path / "data"

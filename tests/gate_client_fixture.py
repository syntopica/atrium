"""The `client` fixture: an HTTP client of the server."""

import pytest
from gate_settings import SETTINGS
from starlette.testclient import TestClient

from atrium.server.build_app import build_app


@pytest.fixture(name="client")
def gate_client_fixture(data):
    with TestClient(build_app(data, SETTINGS), base_url=SETTINGS.url) as opened:
        yield opened

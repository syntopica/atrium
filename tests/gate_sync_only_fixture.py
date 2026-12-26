"""The `sync_only` fixture: a key with one permission."""

import pytest

from atrium.server.add_key import add_key


@pytest.fixture(name="sync_only")
def gate_sync_only_fixture(data):
    return add_key(data, "pusher", frozenset({"sync"}))

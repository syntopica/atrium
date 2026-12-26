"""The `reader` fixture: a key with one permission."""

import pytest

from atrium.server.add_key import add_key


@pytest.fixture(name="reader")
def gate_reader_fixture(data):
    return add_key(data, "reader", frozenset({"read"}))

"""Synthetic records for server tests."""

import pytest

from atrium.server.valid_record import valid_record


@pytest.fixture
def unverified_writers(monkeypatch):
    """Let the server store a writer record that no hosted session could have built.

    For tests of what the index does with a record that has a writer, whatever its shape.
    """
    monkeypatch.setattr(
        "atrium.server.import_records.checked_export",
        lambda sent, _key: sent if valid_record(sent) else None,
    )

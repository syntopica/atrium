"""Keep the caller's server key and instance out of a sync test."""

import pytest


@pytest.fixture(autouse=True)
def sync_environment_fixture(monkeypatch):
    monkeypatch.delenv("ATRIUM_SERVER_KEY", raising=False)
    monkeypatch.delenv("SYNTOPICA_DATA", raising=False)

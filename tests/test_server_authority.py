"""The hosted choice also skips a record that cannot be served."""

import pytest
from server_memory import exported, found, send

pytestmark = pytest.mark.usefixtures("unverified_writers")


def test_an_empty_winner_does_not_hide_an_eligible_predecessor(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    data = tmp_path / "data"
    data.mkdir(mode=0o700)
    kept = exported("a" * 64, model="claude-sonnet-5")
    blank = exported("a" * 64, title="", summary="")

    send(data, [kept])
    send(data, [blank])

    assert found(data / "index.sqlite3", "durable decision")

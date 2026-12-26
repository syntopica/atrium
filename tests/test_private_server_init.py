"""Existing private data must never become server working space."""

import pytest

from atrium.server.init_server import init_server
from atrium.server.server_settings import ServerSettings


def test_private_nonempty_folder_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    data = tmp_path / "private"
    data.mkdir(mode=0o700)
    original = data / "rebuild/original"
    original.parent.mkdir()
    original.write_text("unchanged")
    settings = ServerSettings("1" * 32, "https://memory.example.com", 8765, None, words_only=True)
    with pytest.raises(ValueError, match="not empty"):
        init_server(data, settings)
    assert original.read_text() == "unchanged"
    assert list(data.iterdir()) == [original.parent]

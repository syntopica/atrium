"""Refuse shared server storage before starting a listener."""

import stat

import pytest

from atrium.server.start_server import start_server


def test_start_rejects_shared_folder_before_reading_settings(tmp_path):
    tmp_path.chmod(0o750)
    with pytest.raises(ValueError, match="chmod 700"):
        start_server(tmp_path)


def test_close_existing_index_and_sidecars(tmp_path):
    from atrium.server.require_private_data import require_private_data

    for suffix in ("", "-wal", "-shm"):
        (tmp_path / ("index.sqlite3" + suffix)).touch(mode=0o644)
    require_private_data(tmp_path)
    assert all(stat.S_IMODE(path.stat().st_mode) == 0o600 for path in tmp_path.iterdir())


def test_first_start_creates_a_readable_private_index_before_loading_models(tmp_path, monkeypatch):
    from atrium.server.init_server import init_server
    from atrium.server.server_settings import ServerSettings
    from atrium.store.open_store import open_store

    data = tmp_path / "server"
    init_server(data, ServerSettings("a" * 32, "https://memory.example.org", 8765, None))

    def probe(folder, _settings):
        index = folder / "index.sqlite3"
        assert stat.S_IMODE(index.stat().st_mode) == 0o600
        open_store(index, read_only=True).close()
        raise StopIteration

    monkeypatch.setattr("atrium.server.build_app.build_app", probe)
    monkeypatch.setenv("ATRIUM_THREADS", "1")
    with pytest.raises(StopIteration):
        start_server(data)

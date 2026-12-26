"""Large source decisions have a dedicated request limit."""

import pytest
from starlette.testclient import TestClient
from sync_memory import Server

from atrium.erase.erased_conversations_file import erased_conversations_file
from atrium.server.add_key import add_key
from atrium.server.build_app import build_app
from atrium.server.init_server import init_server
from atrium.server.server_settings import ServerSettings
from atrium.sync.connection import Connection
from atrium.sync.send_source_files import send_source_files
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError


def test_larger_bodies_are_for_source_file_uploads_only(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    server = Server(tmp_path / "server")
    try:
        connection = Connection(server.url, server.key, {})
        large = b"x" * (4 * 1024 * 1024 + 1)
        send_source_files(connection, {"excluded": large})
        assert erased_conversations_file(server.data).read_bytes() == large
        with pytest.raises(SyncError, match="4 MiB"):
            server_request(connection, "POST", "/sync/records", large)
    finally:
        server.stop()


def test_server_enforces_declared_size_by_key_and_route(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    data = tmp_path / "server"
    settings = ServerSettings("1" * 32, "https://memory.example.com", 8765, None, words_only=True)
    source = init_server(data, settings)
    other = add_key(data, "other", frozenset({"sync"}))
    with TestClient(build_app(data, settings), base_url=settings.url) as client:
        for key, method, path, mib in (
            (source, "PUT", "/sync/files/excluded", 32),
            (other, "PUT", "/sync/files/excluded", 4),
            (source, "POST", "/sync/records", 4),
            (source, "POST", "/sync/files/excluded", 4),
        ):
            headers = {
                "Authorization": f"Bearer {key}",
                "Content-Length": str(mib * 1024 * 1024 + 1),
            }
            response = client.request(method, path, headers=headers)
            assert response.status_code == 413

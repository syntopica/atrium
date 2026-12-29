"""Where the memory server listens, and how it starts and stops."""

import http.client
import json
import os
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest
import uvicorn

from atrium.cli import main
from atrium.server.add_key import add_key
from atrium.server.bind_socket import bind_socket
from atrium.server.init_server import init_server
from atrium.server.server_settings import ServerSettings
from atrium.server.start_server import start_server


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))


@pytest.fixture
def folder():
    # Not tmp_path: a Unix socket path is limited to about 100 bytes.
    with tempfile.TemporaryDirectory(dir="/tmp") as name:
        yield Path(name)


def _settings(path):
    return ServerSettings(
        server_id="0" * 32,
        url="http://localhost",
        port=None,
        socket=str(path),
        words_only=True,
    )


def _serve(data, prelude=""):
    code = prelude + "import sys; from atrium.cli import main; sys.exit(main(sys.argv[1:]))"
    return subprocess.Popen(
        [sys.executable, "-c", code, "server", "start", "--data", str(data)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _get(path, key=None):
    connection = http.client.HTTPConnection("localhost", timeout=10)
    connection.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.sock.settimeout(10)
    connection.sock.connect(str(path))
    headers = {} if key is None else {"Authorization": f"Bearer {key}"}
    connection.request("GET", "/sync/state", headers=headers)
    response = connection.getresponse()
    answer = response.status, json.loads(response.read())
    connection.close()
    return answer


def _wait_until_served(process, path):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        assert process.poll() is None, process.communicate()
        try:
            return _get(path)
        except OSError:
            time.sleep(0.05)
    raise AssertionError("the server did not answer")


@pytest.mark.parametrize("umask", [0o000, 0o077])
def test_socket_is_never_open_to_everyone(folder, umask):
    old = os.umask(umask)
    try:
        with bind_socket(folder / "a.sock"):
            assert stat.S_IMODE((folder / "a.sock").stat().st_mode) == 0o660
        assert os.umask(umask) == umask
    finally:
        os.umask(old)


@pytest.mark.parametrize("mode", [0o755, 0o701, 0o1777, 0o770, 0o2730])
def test_socket_folder_open_to_others_is_refused(folder, mode):
    folder.chmod(mode)
    with pytest.raises(PermissionError, match="open to others"):
        bind_socket(folder / "a.sock")
    assert not (folder / "a.sock").exists()


def test_a_group_folder_is_accepted(folder):
    folder.chmod(0o2710)
    bind_socket(folder / "a.sock").close()


def test_a_dead_socket_is_replaced_and_a_live_one_kept(folder):
    bind_socket(folder / "a.sock").close()
    with bind_socket(folder / "a.sock"):
        inode = (folder / "a.sock").stat().st_ino
        with pytest.raises(OSError, match="already served"):
            bind_socket(folder / "a.sock")
        assert (folder / "a.sock").stat().st_ino == inode


@pytest.mark.parametrize("kind", ["file", "link"])
def test_something_that_is_not_a_socket_is_never_removed(folder, kind):
    target = folder / "a.sock"
    if kind == "file":
        target.write_text("notes")
    else:
        target.symlink_to(folder / "elsewhere")
    with pytest.raises(OSError, match="not a socket"):
        bind_socket(target)
    assert target.is_symlink() if kind == "link" else target.read_text() == "notes"


def test_a_second_server_does_not_take_a_live_socket(folder, capsys):
    init_server(folder / "data", _settings(folder / "a.sock"))
    with bind_socket(folder / "a.sock"):
        assert main(["server", "start", "--data", str(folder / "data")]) == 1
        assert (folder / "a.sock").exists()
    assert "already served" in capsys.readouterr().err


def test_the_started_server_asks_for_a_key_and_stops_cleanly(folder):
    path = folder / "a.sock"
    key = init_server(folder / "data", _settings(path))
    process = _serve(folder / "data")
    try:
        assert _wait_until_served(process, path) == (401, {"error": "unauthorized"})
        assert _get(path, key) == (200, {"server_id": "0" * 32, "source": True})
        assert stat.S_IMODE(path.stat().st_mode) == 0o660
        process.send_signal(signal.SIGTERM)
        output = process.communicate(timeout=30)
    finally:
        process.kill()
    assert (process.returncode, output) == (0, ("", ""))
    assert not path.exists()


def _send(path, request):
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(10)
    client.connect(str(path))
    client.sendall(request.encode())
    return client


def _post(key, body, length, extra=""):
    return (
        "POST /mcp HTTP/1.1\r\nHost: localhost\r\n"
        f"Authorization: Bearer {key}\r\n"
        "Accept: application/json, text/event-stream\r\n"
        "Content-Type: application/json\r\n"
        f"{extra}Content-Length: {length}\r\nConnection: close\r\n\r\n{body}"
    )


def test_a_subscription_is_refused_at_once(folder):
    path = folder / "a.sock"
    init_server(folder / "data", _settings(path))
    key = add_key(folder / "data", "pusher", frozenset({"sync"}))
    version = "2026-07-28"
    meta = {
        "io.modelcontextprotocol/protocolVersion": version,
        "io.modelcontextprotocol/clientInfo": {"name": "t", "version": "1"},
        "io.modelcontextprotocol/clientCapabilities": {},
    }
    params = {"notifications": {"toolsListChanged": True}, "_meta": meta}
    body = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": "subscriptions/listen", "params": params}
    )
    extra = f"MCP-Protocol-Version: {version}\r\nMcp-Method: subscriptions/listen\r\n"
    process = _serve(folder / "data")
    try:
        _wait_until_served(process, path)
        with _send(path, _post(key, body, len(body), extra)) as client:
            client.settimeout(5)
            # Read to the end: an open stream times out here.
            answer = b"".join(iter(lambda: client.recv(65536), b""))
    finally:
        process.kill()
        process.communicate()
    assert b"-32601" in answer, answer


# The server drains for 10 s; a second one may take longer than that to start on a
# slow machine, and would then find the socket free.
_LONG_DRAIN = (
    "import uvicorn; init = uvicorn.Config.__init__; "
    "uvicorn.Config.__init__ = lambda self, *a, **k: "
    "init(self, *a, **{**k, 'timeout_graceful_shutdown': 60}); "
)


def test_a_draining_server_keeps_its_socket_to_itself(folder):
    path = folder / "a.sock"
    key = init_server(folder / "data", _settings(path))
    first = _serve(folder / "data", _LONG_DRAIN)
    second = third = None
    try:
        _wait_until_served(first, path)
        # Half a body: the server waits for the rest while it drains.
        with _send(path, _post(key, "{", 100, "Expect: 100-continue\r\n")) as client:
            # Sent when the server starts to read the body: the request is in.
            assert client.recv(100).startswith(b"HTTP/1.1 100")
            first.send_signal(signal.SIGTERM)
            deadline = time.monotonic() + 10
            while True:
                try:
                    _get(path)
                except OSError:
                    break
                assert time.monotonic() < deadline, "the first server still listens"
                time.sleep(0.05)
            assert first.poll() is None
            second = _serve(folder / "data")
            _, errors = second.communicate(timeout=30)
            assert second.returncode == 1
            assert errors.startswith("refused:") and errors.count("\n") == 1
            assert "already served" in errors
        first.communicate(timeout=30)
        third = _serve(folder / "data")
        assert _wait_until_served(third, path)[0] == 401
    finally:
        for process in (first, second, third):
            if process is not None:
                process.kill()
                process.communicate()


def test_a_port_listens_on_this_machine_only(folder, monkeypatch):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    settings = ServerSettings("0" * 32, "http://localhost", port, None, words_only=True)
    init_server(folder / "data", settings)
    listened = []

    def run(self, sockets=None):
        listened.extend(s.getsockname() for s in sockets)
        assert self.config.access_log is False

    monkeypatch.setattr(uvicorn.Server, "run", run)
    old = signal.getsignal(signal.SIGTERM)
    try:
        assert start_server(folder / "data") == 0
    finally:
        signal.signal(signal.SIGTERM, old)
    assert listened == [("127.0.0.1", port)]


def test_start_refuses_a_folder_that_is_not_a_server(folder, capsys):
    assert main(["server", "start", "--data", str(folder / "none")]) == 1
    assert capsys.readouterr().err.startswith("refused:")
    assert not (folder / "none").exists()


def test_init_makes_a_relative_socket_absolute(folder, monkeypatch):
    monkeypatch.chdir(folder)
    args = ["server", "init", "--url", "https://memory.example.com", "--socket", "a.sock"]
    assert main([*args, "--data", "data"]) == 0
    assert ServerSettings.read(folder / "data").socket == str(Path.cwd() / "a.sock")

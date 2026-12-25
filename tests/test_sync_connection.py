"""`atrium connect` and `atrium sync`: the address, the key and bad answers."""

import io
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from server_memory import exported, found
from sync_memory import Computer, Server

from atrium.cli import main
from atrium.sync.connect import connect
from atrium.sync.connection import Connection
from atrium.sync.server_request import server_request
from atrium.sync.sync_error import SyncError


@pytest.fixture(autouse=True)
def _environment(monkeypatch):
    monkeypatch.delenv("ATRIUM_SERVER_KEY", raising=False)
    monkeypatch.delenv("SYNTOPICA_DATA", raising=False)


@pytest.fixture
def server(tmp_path):
    running = Server(tmp_path / "data")
    yield running
    running.stop()


@pytest.fixture
def computer(tmp_path, monkeypatch, server):
    one = Computer(tmp_path / "one", monkeypatch)
    one.connect(server)
    return one


class Bad(BaseHTTPRequestHandler):
    """Answer everything with the server's ``status`` and ``location``."""

    def do_GET(self):
        self.server.seen.append(self.headers.get("Authorization"))
        self.send_response(self.server.status)
        if self.server.location:
            self.send_header("Location", self.server.location)
        self.end_headers()
        self.wfile.write(b"<html>the-body-of-the-answer</html>")

    def log_message(self, *_args):
        pass


def _bad(status, location=None):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Bad)
    server.status, server.location, server.seen = status, location, []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.mark.parametrize(
    "answer", ["redirect to another host", "502 with HTML", "200 with HTML", "connection refused"]
)
def test_a_bad_answer_keeps_the_state_and_the_key(computer, server, answer):
    computer.records(exported("conv"))
    computer.sync()
    before = computer.saved()
    other = _bad(200)
    bad = {
        "redirect to another host": lambda: _bad(
            302, f"http://localhost:{other.server_port}/sync/state"
        ),
        "502 with HTML": lambda: _bad(502),
        "200 with HTML": lambda: _bad(200),
        "connection refused": lambda: None,
    }[answer]()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = bad.server_port if bad else probe.getsockname()[1]
    path = computer.state / "connect.json"
    document = json.loads(path.read_text())
    path.write_text(json.dumps({**document, "url": f"http://127.0.0.1:{port}"}))

    with pytest.raises(SyncError) as error:
        computer.sync()

    message = str(error.value)
    assert server.key not in message
    assert "body-of-the-answer" not in message
    assert "\n" not in message
    assert computer.saved() == before
    assert other.seen == []
    other.shutdown()
    if bad:
        bad.shutdown()


def test_a_failed_connect_keeps_the_earlier_one(computer):
    path = computer.state / "connect.json"
    before = path.read_bytes()
    bad = _bad(502)
    try:
        with pytest.raises(SyncError):
            connect(computer.state, f"http://127.0.0.1:{bad.server_port}", "atrium_x", {})
    finally:
        bad.shutdown()

    assert path.read_bytes() == before


@pytest.mark.parametrize(
    "url",
    [
        "http://memory.example.com",
        "http://127.0.0.1@memory.example.com",
        "http://localhost.example.com",
        "http://localhost%2eexample.com",
        "https://user:pw@memory.example.com",
        "https://memory.example.com?key=1",
        "https://memory.example.com#part",
        "https://memory.example.com:port",
        "ftp://localhost",
        "memory.example.com",
    ],
)
def test_http_is_refused_except_on_localhost(tmp_path, url):
    with pytest.raises(SyncError) as error:
        connect(tmp_path / "state", url, "atrium_x", {})

    assert "address" in str(error.value)
    assert not (tmp_path / "state").exists()


@pytest.mark.parametrize("key", ["atrium_x\ny", "atrium_ñ", "a b"])
def test_a_key_that_cannot_be_a_header_is_refused_unquoted(server, tmp_path, key):
    with pytest.raises(SyncError) as error:
        connect(tmp_path / "state", server.url, key, {})

    assert key not in str(error.value)


def test_plain_http_ignores_the_proxy_of_the_environment(server, monkeypatch):
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:1")
    monkeypatch.delenv("no_proxy", raising=False)
    monkeypatch.delenv("NO_PROXY", raising=False)

    answer = server_request(Connection(server.url, server.key, {}), "GET", "/sync/state")

    assert answer["source"] is True


def test_the_key_is_not_an_argument_and_not_in_any_output(server, tmp_path, monkeypatch, capsys):
    one = Computer(tmp_path / "one", monkeypatch)
    one.records(exported("conv"))
    monkeypatch.setattr("sys.stdin", io.StringIO(server.key + "\n"))

    assert main(["connect", server.url, "--pages", f"brain={one.notes}"]) == 0
    assert main(["sync"]) == 0

    with pytest.raises(SystemExit):
        main(["connect", "--help"])
    output = capsys.readouterr()
    assert server.key not in output.out + output.err
    assert "--key" not in output.out
    assert "sent 1" in output.out
    assert server.key not in (one.state / "sync" / "state.json").read_text()


def test_the_key_of_the_environment_is_used_and_never_stored(server, tmp_path, monkeypatch):
    one = Computer(tmp_path / "one", monkeypatch)
    one.records(exported("conv"))
    monkeypatch.setenv("ATRIUM_SERVER_KEY", server.key)

    assert main(["connect", server.url]) == 0
    assert main(["sync"]) == 0

    assert server.key not in (one.state / "connect.json").read_text()
    assert len(found(server.data / "index.sqlite3", "durable")) == 1


def test_connect_refuses_a_pages_folder_that_is_not_there(server, tmp_path, monkeypatch, capsys):
    one = Computer(tmp_path / "one", monkeypatch)
    monkeypatch.setattr("sys.stdin", io.StringIO(server.key))

    assert main(["connect", server.url, "--pages", f"brain={tmp_path / 'none'}"]) == 1
    assert not (one.state / "connect.json").exists()
    assert "folder" in capsys.readouterr().err


@pytest.mark.parametrize("scheme", ["http", "HTTP", "HtTp"])
def test_the_key_never_reaches_a_proxy(computer, server, monkeypatch, scheme):
    computer.records()
    proxy = _bad(200)
    monkeypatch.setenv("http_proxy", f"http://127.0.0.1:{proxy.server_port}")
    monkeypatch.delenv("no_proxy", raising=False)
    monkeypatch.delenv("NO_PROXY", raising=False)
    url = server.url.replace("http", scheme, 1)
    try:
        server_request(Connection(url, server.key, {}), "GET", "/sync/state")
        # A connect.json edited by hand.
        path = computer.state / "connect.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "url": url}))
        computer.sync()
        connect(computer.state, url, server.key, {})
    finally:
        proxy.shutdown()

    assert proxy.seen == []
    assert json.loads(path.read_text())["url"] == server.url


def test_connecting_again_keeps_the_page_folders(computer, server, monkeypatch, capsys):
    computer.pages(kettle="The kettle is blue.")
    computer.sync()
    monkeypatch.setattr("sys.stdin", io.StringIO(server.key))
    capsys.readouterr()

    assert main(["connect", server.url]) == 0

    output = capsys.readouterr().out
    assert "brain" in output
    assert str(computer.notes) not in output
    assert computer.sync().pages_removed == 0
    stored = json.loads((computer.state / "connect.json").read_text())["pages"]
    assert stored == {"brain": str(computer.notes)}


def test_new_page_folders_replace_the_earlier_ones(computer, server, tmp_path, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(server.key))

    assert main(["connect", server.url, "--pages", f"other={tmp_path}"]) == 0

    stored = json.loads((computer.state / "connect.json").read_text())["pages"]
    assert stored == {"other": str(tmp_path)}


def _connect(monkeypatch, capsys, server, url=None, *more):
    monkeypatch.setattr("sys.stdin", io.StringIO(server.key))
    capsys.readouterr()
    assert main(["connect", url or server.url, *more]) == 0
    return capsys.readouterr().out


def _stored(computer):
    return json.loads((computer.state / "connect.json").read_text())["pages"]


@pytest.fixture
def other(tmp_path):
    running = Server(tmp_path / "other-data")
    yield running
    running.stop()


def test_the_same_address_keeps_the_page_folders(computer, server, monkeypatch, capsys):
    computer.pages(kettle="The kettle is blue.")

    output = _connect(monkeypatch, capsys, server, server.url.replace("http", "HTTP", 1) + "/")

    assert "kept the page folders of: brain" in output
    assert _stored(computer) == {"brain": str(computer.notes)}


def test_another_server_is_not_given_the_page_folders(computer, other, monkeypatch, capsys):
    computer.pages(kettle="The kettle is blue.")

    output = _connect(monkeypatch, capsys, other)

    assert "not kept (brain)" in output
    assert "--pages" in output
    assert "kept the page folders of" not in output
    assert str(computer.notes) not in output
    assert _stored(computer) == {}


def test_another_server_gets_the_given_folders_only(computer, other, tmp_path, monkeypatch, capsys):
    computer.pages(kettle="The kettle is blue.")

    output = _connect(monkeypatch, capsys, other, None, "--pages", f"new={tmp_path}")

    assert output == "connected\n"
    assert _stored(computer) == {"new": str(tmp_path)}


@pytest.mark.parametrize(
    "earlier", ["{", '{"url": "ftp://example.com", "pages": {"brain": "/x"}}', '{"pages": 3}']
)
def test_a_damaged_connection_file_counts_as_none(computer, server, monkeypatch, capsys, earlier):
    (computer.state / "connect.json").write_text(earlier)

    assert _connect(monkeypatch, capsys, server) == "connected\n"
    assert _stored(computer) == {}

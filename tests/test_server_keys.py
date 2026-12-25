"""The server folder and its access keys."""

import contextlib
import dataclasses
import json
import re
import stat
from concurrent.futures import ThreadPoolExecutor

import pytest

from atrium.cli import main
from atrium.server.add_key import add_key
from atrium.server.init_server import init_server
from atrium.server.key_digest import key_digest
from atrium.server.read_keys import read_keys
from atrium.server.revoke_key import revoke_key
from atrium.server.server_settings import ServerSettings

SETTINGS = ServerSettings(
    server_id="0" * 32,
    url="https://memory.example.com",
    port=8765,
    socket=None,
    words_only=True,
)


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))


@pytest.fixture
def data(tmp_path):
    init_server(tmp_path / "data", SETTINGS)
    return tmp_path / "data"


def _names(data):
    return [key.name for key in read_keys(data).values()]


def _snapshot(folder):
    return {p: (p.stat().st_mode, p.read_bytes()) for p in folder.rglob("*") if p.is_file()}


def test_init_creates_a_private_folder_and_one_source_key(tmp_path):
    key = init_server(tmp_path / "data", SETTINGS)
    assert re.fullmatch(r"atrium_[A-Za-z0-9_-]{43}", key)
    assert stat.S_IMODE((tmp_path / "data").stat().st_mode) == 0o700
    [(digest, stored)] = read_keys(tmp_path / "data").items()
    assert digest == key_digest(key)
    assert (stored.name, stored.permissions, stored.source) == ("source", {"sync"}, True)
    assert re.fullmatch(r"[0-9a-f]{8}", stored.key_id)
    for path in (tmp_path / "data").iterdir():
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert ServerSettings.read(tmp_path / "data") == SETTINGS
    assert (SETTINGS.threads, SETTINGS.max_requests) == (4, 8)


def test_no_file_holds_the_key_itself(tmp_path):
    keys = [init_server(tmp_path / "data", SETTINGS)]
    keys.append(add_key(tmp_path / "data", "phone", frozenset({"read"})))
    files = [p for p in (tmp_path / "data").rglob("*") if p.is_file()]
    assert files
    assert not any(key in path.read_text() for key in keys for path in files)


def test_init_closes_an_empty_open_folder(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data").chmod(0o755)
    init_server(tmp_path / "data", SETTINGS)
    assert stat.S_IMODE((tmp_path / "data").stat().st_mode) == 0o700


def test_init_refuses_an_open_folder_that_holds_other_files(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data").chmod(0o755)
    (tmp_path / "data" / "notes.txt").write_text("invented")
    with pytest.raises(ValueError, match="open to others"):
        init_server(tmp_path / "data", SETTINGS)
    assert stat.S_IMODE((tmp_path / "data").stat().st_mode) == 0o755
    assert [p.name for p in (tmp_path / "data").iterdir()] == ["notes.txt"]


def test_init_refuses_a_folder_that_already_has_settings(data):
    data.chmod(0o755)
    before = _snapshot(data)
    with pytest.raises(FileExistsError):
        init_server(data, SETTINGS)
    assert _snapshot(data) == before
    assert stat.S_IMODE(data.stat().st_mode) == 0o755


def test_revoked_key_is_gone_and_its_name_cannot_be_reused(data):
    add_key(data, "phone", frozenset({"read"}))
    revoke_key(data, "phone")
    assert "phone" not in _names(data)
    with pytest.raises(ValueError, match="phone"):
        add_key(data, "phone", frozenset({"read"}))


@pytest.mark.parametrize("name", ["nobody", "phone"])
def test_revoking_an_unknown_or_revoked_name_fails(data, name):
    add_key(data, "phone", frozenset({"read"}))
    revoke_key(data, "phone")
    with pytest.raises(ValueError, match=name):
        revoke_key(data, name)


def test_only_one_active_source_key(data):
    with pytest.raises(ValueError, match="source"):
        add_key(data, "laptop", frozenset({"sync"}), source=True)
    revoke_key(data, "source")
    add_key(data, "laptop", frozenset({"sync"}), source=True)


def test_concurrent_adds_keep_names_and_the_source_unique(data):
    revoke_key(data, "source")

    def attempt(number):
        with contextlib.suppress(ValueError):
            add_key(data, f"laptop{number % 8}", frozenset({"sync"}), source=number < 8)

    with ThreadPoolExecutor(16) as pool:
        list(pool.map(attempt, range(32)))
    names = _names(data)
    assert len(names) == len(set(names))
    assert sum(key.source for key in read_keys(data).values()) == 1


@pytest.mark.parametrize("permissions", [{"write"}, {"read", "write"}, set()])
def test_unknown_permission_is_refused(data, permissions):
    with pytest.raises(ValueError, match="read, remember"):
        add_key(data, "phone", frozenset(permissions))


def test_source_requires_the_sync_permission(data):
    revoke_key(data, "source")
    with pytest.raises(ValueError, match="sync"):
        add_key(data, "laptop", frozenset({"read"}), source=True)


@pytest.mark.parametrize("name", ["", "  ", "a\nb", "a\x1b[31m", "x" * 65])
def test_a_name_that_is_not_a_short_label_is_refused(data, name):
    with pytest.raises(ValueError, match="name"):
        add_key(data, name, frozenset({"read"}))


@pytest.mark.parametrize(
    "change",
    [
        {"socket": "/tmp/atrium.sock"},
        {"port": None},
        {"port": 0},
        {"port": 65536},
        {"port": None, "socket": ""},
        {"url": "http://memory.example.com"},
        {"url": "memory.example.com"},
        {"url": "https://"},
        {"url": "https://memory.example.com:port"},
        {"threads": 0},
        {"max_requests": 0},
    ],
)
def test_bad_settings_are_refused(change):
    with pytest.raises(ValueError):
        dataclasses.replace(SETTINGS, **change)


@pytest.mark.parametrize("url", ["http://localhost:8765", "http://127.0.0.1"])
def test_plain_http_is_allowed_on_this_machine(url):
    assert dataclasses.replace(SETTINGS, url=url).url == url


def test_cli_prints_a_new_key_once_and_lists_without_digests(tmp_path, capsys):
    data = str(tmp_path / "data")
    init = ["server", "init", "--url", "https://memory.example.com", "--socket", "/tmp/a.sock"]
    assert main([*init, "--data", data, "--words-only", "--threads", "2"]) == 0
    source = capsys.readouterr().out.strip()
    assert key_digest(source) in read_keys(tmp_path / "data")
    settings = ServerSettings.read(tmp_path / "data")
    assert (settings.socket, settings.port, settings.threads) == ("/tmp/a.sock", None, 2)
    assert settings.words_only
    assert re.fullmatch(r"[0-9a-f]{32}", settings.server_id)

    add = ["server", "key", "add", "phone", "--allow", "read", "--allow", "remember"]
    assert main([*add, "--data", data]) == 0
    phone = capsys.readouterr().out.strip()
    stored = read_keys(tmp_path / "data")[key_digest(phone)]
    (tmp_path / "data" / "receipts").mkdir()
    receipt = tmp_path / "data" / "receipts" / f"{stored.key_id}.json"
    receipt.write_text(json.dumps({"last_use": "2026-01-02T03:04:05+00:00"}))

    assert main(["server", "key", "list", "--data", data]) == 0
    listed = capsys.readouterr().out
    assert listed.splitlines() == [
        f"source\tsync\t{stored.created}\tnever",
        f"phone\tread,remember\t{stored.created}\t2026-01-02T03:04:05+00:00",
    ]
    assert key_digest(phone) not in listed

    assert main(["server", "key", "revoke", "phone", "--data", data]) == 0
    assert _names(tmp_path / "data") == ["source"]


@pytest.mark.parametrize(
    "argv",
    [
        ["server", "init", "--url", "http://memory.example.com", "--port", "1"],
        ["server", "init", "--url", "https://memory.example.com"],
        ["server", "key", "list"],
        ["server", "key", "add", "phone", "--allow", "read"],
        ["server", "key", "revoke", "phone"],
    ],
)
def test_cli_reports_a_refusal_in_one_line_and_creates_nothing(tmp_path, capsys, argv):
    assert main([*argv, "--data", str(tmp_path / "data")]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert len(captured.err.splitlines()) == 1
    assert not (tmp_path / "data").exists()

"""A freshly installed command can reach the same index with no wrapper."""

import json

from atrium.cli import main
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.state.archive_path import archive_path
from atrium.state.state_directory import state_directory
from atrium.store.open_store import open_store


def test_default_instance_serves_context_from_an_unrelated_checkout(
    isolated_home, tmp_path, monkeypatch, capsys
):
    checkout = tmp_path / "checkout"
    (checkout / ".git").mkdir(parents=True)
    monkeypatch.chdir(checkout)
    data = isolated_home / "data"
    data.mkdir()
    (data / "syntopica.config.json").write_text("{}")
    (data / "syntopica.local.json").write_text('{"atrium":{"path":"local"}}')
    pointer = isolated_home / ".config/atrium/instance"
    pointer.parent.mkdir(parents=True)
    pointer.write_bytes(b"\xef\xbb\xbf~/data\r\n")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "other"))
    assert state_directory() == data / "local"
    assert archive_path() == data / "conversations/archive.jsonl"
    assert forget_ledger_file() == data / "forget/ledger.jsonl"
    open_store(data / "local/index.sqlite3").close()
    assert main(["context", "fixture", "--lane", "words", "--json"]) == 0
    response = json.loads(capsys.readouterr().out)
    assert response["configuration"]["via"] == "default_file"
    assert response["configuration"]["source"] == str(data / "syntopica.local.json")
    assert not (isolated_home / ".atrium").exists()

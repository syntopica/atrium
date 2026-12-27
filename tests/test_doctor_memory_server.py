"""A computer that asks a memory server needs no index; the doctor asks the server instead."""

import json
from pathlib import Path

import pytest
from engine_server import EngineServer, filled
from fake_models import install_fake_models

from atrium.cli import main
from atrium.doctor.run_doctor import run_doctor
from atrium.state.state_directory import state_directory


@pytest.fixture
def server(tmp_path, monkeypatch):
    install_fake_models(monkeypatch)
    opened = EngineServer(filled(tmp_path / "data"))
    yield opened
    opened.stop()


def _choose(url, key):
    folder = Path.home() / ".config" / "atrium"
    folder.mkdir(parents=True, exist_ok=True)
    command = folder / "headers"
    command.write_text("#!/bin/sh\necho '" + json.dumps({"Authorization": f"Bearer {key}"}) + "'\n")
    command.chmod(0o700)
    (folder / "hosted.json").write_text(json.dumps({"url": url, "headers_command": str(command)}))


def _checks():
    state = state_directory({}, Path("/"))
    state.mkdir(parents=True, exist_ok=True)
    index = state / "index.sqlite3"
    found = run_doctor(index, state / "archive.jsonl", state / "stamp", state / "registry")
    return {finding.check: finding for finding in found}


def test_an_answering_server_replaces_the_missing_index(server):
    _choose(server.url, server.key)
    checks = _checks()
    assert checks["memory-server"].severity == "ok"
    assert "index" not in checks


def test_a_silent_server_is_broken_when_there_is_no_index():
    _choose("http://127.0.0.1:1", "not-a-key")
    checks = _checks()
    assert checks["memory-server"].severity == "broken"
    assert "not-a-key" not in checks["memory-server"].summary


def test_without_a_server_the_missing_index_is_reported():
    checks = _checks()
    assert "memory-server" not in checks
    assert checks["index"].code == "index_missing"


def test_status_says_who_answers_when_there_is_no_index(server, capsys):
    index = state_directory({}, Path("/")) / "index.sqlite3"
    assert main(["status"]) == 1
    assert "no index at" in capsys.readouterr().err
    _choose(server.url, server.key)
    assert main(["status"]) == 0
    assert "memory server answers" in capsys.readouterr().out
    _choose("http://127.0.0.1:1", "not-a-key")
    assert main(["status"]) == 1
    assert "does not answer" in capsys.readouterr().out
    assert not index.exists()

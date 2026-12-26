"""Reconciliation does not certify damage or publish an incomplete read."""

import json
import threading
from argparse import Namespace
from pathlib import Path

import pytest
from server_memory import access_key, exported, found, send

from atrium.commands.run_server import run_server
from atrium.ingest.record_identity import record_identity
from atrium.server.hosted_since import hosted_since
from atrium.server.import_source_file import import_source_file
from atrium.server.init_server import init_server
from atrium.server.maintain import maintain
from atrium.server.rebuild_index import rebuild_index
from atrium.server.server_settings import ServerSettings
from atrium.server.wanted_records import wanted_records
from atrium.sync.record_digest import record_digest
from atrium.synthesize.record_path import record_path


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    folder = tmp_path / "server"
    init_server(folder, ServerSettings("1" * 32, "https://example.com", 8765, None))
    return folder


def test_rebuild_refuses_an_uninitialized_folder_before_cleanup(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    work = tmp_path / "rebuild"
    work.mkdir()
    original = work / "original"
    original.write_bytes(b"keep")
    with pytest.raises(FileNotFoundError):
        rebuild_index(tmp_path)
    assert original.read_bytes() == b"keep"


def test_rebuild_protects_the_index_and_refuses_an_open_folder(data):
    data.chmod(0o755)
    with pytest.raises(ValueError, match="chmod"):
        rebuild_index(data)
    data.chmod(0o700)
    rebuild_index(data)
    assert (data / "index.sqlite3").stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("policy", ["forget", "excluded"])
@pytest.mark.parametrize("damage", [b"{", b"{}"])
def test_damage_cannot_hide_a_deletion(data, policy, damage):
    record = exported("gone")
    send(data, [record, exported("kept")])
    path = record_path(data / "synthesis", record.job_key)
    content = path.read_bytes()
    path.write_bytes(damage)
    rid = record_identity("synthesis/gone", "gone-ep-1")
    event = json.dumps({"record_id": rid, "event": "forget"}) + "\n"
    assert import_source_file(data, policy, event.encode() if policy == "forget" else b"gone\n")
    maintain(data, threading.Lock(), words_only=True)
    assert not found(data / "index.sqlite3", "gone")
    assert found(data / "index.sqlite3", "kept")
    assert not (data / "applied-removals").exists()
    path.write_bytes(content)
    maintain(data, threading.Lock(), words_only=True)
    assert not path.exists()
    assert (data / "applied-removals").exists()


def test_io_error_preserves_the_served_index(data, monkeypatch):
    record = exported("held")
    send(data, [record])
    path = record_path(data / "synthesis", record.job_key)
    original = Path.open

    def fail(self, *args, **kwargs):
        if self == path:
            raise PermissionError
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", fail)
    with pytest.raises(PermissionError):
        rebuild_index(data)
    assert found(data / "index.sqlite3", "held")


@pytest.mark.parametrize("damage", [b"{", b"{}", b"\xff"])
def test_rebuild_quarantines_damage_and_requests_a_repair(data, capsys, damage):
    record = exported("damaged")
    send(data, [record, exported("kept")])
    path = record_path(data / "synthesis", record.job_key)
    path.write_bytes(damage)
    assert run_server(Namespace(action="rebuild", data=data)) == 1
    assert "1 damaged" in capsys.readouterr().err
    assert path.with_name(path.name + ".damaged").read_bytes() == damage
    assert not found(data / "index.sqlite3", "damaged")
    assert found(data / "index.sqlite3", "kept")
    assert wanted_records(data, {record.job_key: record_digest(record)}, access_key()) == [
        record.job_key
    ]
    assert send(data, [record]) == {record.job_key: "stored"}
    assert found(data / "index.sqlite3", "damaged")


@pytest.mark.usefixtures("unverified_writers")
def test_rebuild_recovers_delivery_order_and_pending_work(data):
    records = [exported("newer"), exported("older")]
    for item in records:
        item.record["writer"] = {"key": "id", "name": "mobile"}
    records[1].record["authored_at"] = "2025-01-01T00:00:00Z"
    send(data, records)
    (data / "hosted.jsonl").write_bytes(b"")
    (data / "unindexed.json").write_bytes(b"{")
    rebuild_index(data)
    rebuild_index(data)
    assert [item["record"]["conversation_id"] for item in hosted_since(data, 0)[1]] == [
        "older",
        "newer",
    ]
    assert send(data, [exported("later")]) == {exported("later").job_key: "stored"}


def test_recipe_maintenance_reports_damage_before_marking_success(data, caplog):
    record = exported("damaged")
    send(data, [record])
    record_path(data / "synthesis", record.job_key).write_bytes(b"{")
    assert import_source_file(data, "recipes", b'{"model_priority":[]}')
    maintain(data, threading.Lock(), words_only=True)
    assert "recipes failed" in caplog.text
    assert not (data / "applied-recipes").exists()


def test_rebuild_preserves_an_unrelated_file_in_the_work_folder(data):
    work = data / "rebuild"
    work.mkdir()
    original = work / "original"
    original.write_bytes(b"keep")
    rebuild_index(data)
    assert original.read_bytes() == b"keep"


def test_an_unreadable_directory_does_not_leave_forgotten_rows(data, monkeypatch):
    record = exported("gone")
    send(data, [record])
    folder = record_path(data / "synthesis", record.job_key).parent
    original = Path.iterdir

    def fail(self):
        if self == folder:
            raise PermissionError
        return original(self)

    monkeypatch.setattr(Path, "iterdir", fail)
    assert import_source_file(data, "excluded", b"gone\n")
    maintain(data, threading.Lock(), words_only=True)
    assert not found(data / "index.sqlite3", "gone")
    assert not (data / "applied-removals").exists()

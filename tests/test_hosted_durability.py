"""A hosted receipt must follow a durable copy, including after interrupted writes."""

import json
import os

import pytest
from hosted_memory import remembered, seeded, session_key
from sync_memory import Computer, Server

from atrium.synthesize.record_path import record_path
from atrium.synthesize.write_record import write_record


@pytest.mark.parametrize("broken", [b"{", b"\xff"])
def test_write_repairs_only_invalid_json(tmp_path, monkeypatch, broken):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    path = record_path(tmp_path, "same")
    path.parent.mkdir()
    path.write_bytes(broken)
    write_record(tmp_path, "same", {"first": True})
    write_record(tmp_path, "same", {"other": True})
    assert json.loads(path.read_bytes()) == {"first": True}


def test_received_record_is_repaired_and_synced_before_receipt(tmp_path, monkeypatch):
    computer = Computer(tmp_path / "computer", monkeypatch)
    server = Server(tmp_path / "server")
    synced = []
    fsync = os.fsync

    def observed(fd):
        synced.append(os.fstat(fd).st_ino)
        fsync(fd)

    try:
        seeded(computer, server)
        monkeypatch.setattr(os, "fsync", observed)
        key = session_key(server)
        remembered(server, key)
        [remote] = [
            p
            for p in (server.data / "synthesis/records").glob("*.json")
            if json.loads(p.read_bytes()).get("writer")
        ]
        assert remote.stat().st_ino in synced
        assert remote.parent.stat().st_ino in synced
        local = computer.state / "synthesis/records" / remote.name
        local.write_bytes(b"{")
        synced.clear()
        computer.sync()
        assert json.loads(local.read_bytes()) == json.loads(remote.read_bytes())
        assert local.stat().st_ino in synced
        assert local.parent.stat().st_ino in synced
        remote.write_bytes(b"{")
        remembered(server, key)
        assert json.loads(remote.read_bytes())["job_key"] == local.stem
    finally:
        server.stop()


def test_failed_directory_sync_leaves_the_cursor_for_a_retry(tmp_path, monkeypatch):
    computer = Computer(tmp_path / "computer", monkeypatch)
    server = Server(tmp_path / "server")

    def denied(_path):
        raise OSError("injected fsync failure")

    try:
        seeded(computer, server)
        remembered(server, session_key(server))
        with monkeypatch.context() as patch:
            patch.setattr("atrium.synthesize.sync_record_file.fsync_directory", denied)
            with pytest.raises(OSError, match="injected fsync failure"):
                computer.sync()
        assert json.loads(computer.saved())["hosted_after"] == 0
        computer.sync()
        assert json.loads(computer.saved())["hosted_after"] == 1
    finally:
        server.stop()

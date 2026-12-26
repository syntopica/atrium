"""A published record is durable, and a second claim on its key is never lost."""

import json
import os
from pathlib import Path

import pytest

from atrium.synthesize.record_path import record_path
from atrium.synthesize.write_record import write_record

KEY = "k" * 32
FIRST = {"job_key": KEY, "conversation_id": "c", "episode_id": "e", "output": {"title": "first"}}
SECOND = {**FIRST, "output": {"title": "second"}}


def _divergent(registry):
    return [json.loads(p.read_text()) for p in (registry / "records.divergent").glob("*.json")]


def test_a_divergent_claim_is_kept_beside_the_first_and_reported(tmp_path, caplog):
    write_record(tmp_path, KEY, FIRST)
    write_record(tmp_path, KEY, SECOND)
    write_record(tmp_path, KEY, SECOND)

    assert json.loads(record_path(tmp_path, KEY).read_text()) == FIRST
    assert _divergent(tmp_path) == [SECOND]
    assert "records.divergent" in caplog.text


def test_a_repeat_that_differs_only_in_bookkeeping_is_not_a_divergence(tmp_path):
    write_record(tmp_path, KEY, {**FIRST, "duration_ms": 1, "authored_at": "a"})
    write_record(tmp_path, KEY, {**FIRST, "duration_ms": 2, "authored_at": "b"})

    assert _divergent(tmp_path) == []


def test_the_loser_of_a_publishing_race_is_kept(tmp_path, monkeypatch):
    real = os.link

    def raced(source, destination):
        monkeypatch.setattr(os, "link", real)
        record_path(tmp_path, KEY).write_text(json.dumps(FIRST))
        real(source, destination)

    monkeypatch.setattr(os, "link", raced)
    write_record(tmp_path, KEY, SECOND)

    assert json.loads(record_path(tmp_path, KEY).read_text()) == FIRST
    assert _divergent(tmp_path) == [SECOND]


def test_the_file_and_its_directory_are_synced(tmp_path, monkeypatch):
    synced = []
    real = os.fsync

    def noted(descriptor):
        synced.append(os.fstat(descriptor).st_ino)
        real(descriptor)

    monkeypatch.setattr(os, "fsync", noted)
    path = write_record(tmp_path, KEY, FIRST)

    assert {path.stat().st_ino, path.parent.stat().st_ino, tmp_path.stat().st_ino} <= set(synced)


def test_an_unreadable_record_is_never_repaired_as_damaged(tmp_path, monkeypatch):
    write_record(tmp_path, KEY, FIRST)
    before = record_path(tmp_path, KEY).read_bytes()

    def failing(*_args, **_kwargs):
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(Path, "read_text", failing)
    with pytest.raises(OSError, match="Input/output"):
        write_record(tmp_path, KEY, SECOND)
    monkeypatch.undo()

    assert record_path(tmp_path, KEY).read_bytes() == before

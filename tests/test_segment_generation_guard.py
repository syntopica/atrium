"""Only a full ingest may establish the generation a pending slice belongs to."""

import json

import pytest
from test_archive_generation_and_parity import EXPORT, MATERIALIZED, SLICE, TARGET

from atrium.cli import main


@pytest.fixture
def state(tmp_path, monkeypatch):
    state = tmp_path / "state"
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    return state


def test_generation_only_does_not_create_an_index(state, capsys):
    assert main(["status", "--generation-only"]) == 0
    assert not capsys.readouterr().out
    assert not (state / "index.sqlite3").exists()
    assert main(["ingest", str(EXPORT)]) == 0
    capsys.readouterr()
    assert main(["status", "--generation-only"]) == 0
    assert not capsys.readouterr().out
    assert main(["ingest", str(MATERIALIZED)]) == 0
    capsys.readouterr()
    assert main(["status", "--generation-only"]) == 0
    assert capsys.readouterr().out == TARGET + "\n"


@pytest.mark.parametrize("empty", [True, False])
@pytest.mark.parametrize("base", [None, EXPORT, MATERIALIZED])
def test_refused_slice_never_changes_the_index_or_refresh_stamp(state, tmp_path, empty, base):
    index = state / "index.sqlite3"
    stamp = state / "last-refresh"
    archive = tmp_path / "slice.jsonl"
    content = SLICE.read_text()
    if empty:
        archive.write_text(json.dumps({**json.loads(content.splitlines()[0]), "records": 0}) + "\n")
    else:
        archive.write_text(content)
    if base:
        assert main(["ingest", str(base)]) == 0
        stamp.write_text("123")
    before = index.read_bytes() if base else None
    assert main(["ingest", "--partial", str(archive)]) == 5
    assert (index.read_bytes() if index.exists() else None) == before
    assert (stamp.read_text() if stamp.exists() else None) == ("123" if base else None)


def test_generation_is_checked_again_after_reserving_the_writer(state, monkeypatch):
    assert main(["ingest", str(MATERIALIZED)]) == 0
    original = json.loads(SLICE.read_text().splitlines()[0])["generationId"]
    monkeypatch.setattr("atrium.ingest.ingest_transaction.index_generation", lambda _: original)
    assert main(["ingest", "--partial", str(SLICE)]) == 5


def test_a_misplaced_manifest_cannot_bypass_the_guard(state, tmp_path):
    header, body = SLICE.read_text().split("\n", 1)
    archive = tmp_path / "late.jsonl"
    archive.write_text(body + "\n" + header + "\n")
    with pytest.raises(ValueError, match="misplaced"):
        main(["ingest", "--partial", str(archive)])
    assert not (state / "last-refresh").exists()


def test_line_aligned_truncation_cannot_sweep_the_index(state, tmp_path, capsys):
    assert main(["ingest", str(MATERIALIZED)]) == 0
    index = state / "index.sqlite3"
    before = index.read_bytes()
    stamp = state / "last-refresh"
    stamp.write_text("123")
    lines = MATERIALIZED.read_text().splitlines()
    assert json.loads(lines[0])["records"] == len(lines) - 1
    damaged = tmp_path / "short.jsonl"
    damaged.write_text("\n".join(lines[:-1]) + "\n")
    assert main(["ingest", str(damaged)]) == 2
    assert "manifest" in capsys.readouterr().err
    assert index.read_bytes() == before
    assert stamp.read_text() == "123"

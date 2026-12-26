"""What applying scribe's erasure plan removes, keeps and remembers."""

import json

import numpy as np
import pytest
from atrium_state_fixture import atrium_state_fixture  # noqa: F401
from count_records_of import count_records_of as _count
from erasable_instance import erasable_instance as _erasable
from query_index import query_index as _query
from scribe_erased_id import CLAUDE
from scribe_materialized import MATERIALIZED
from scribe_plan import PLAN

from atrium.cli import main


def test_without_apply_erase_reports_and_changes_nothing(state, capsys):
    index, registry, _backup, _codex = _erasable(state)
    capsys.readouterr()
    assert main(["--index", str(index), "erase", "--plan", str(PLAN)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report == {
        "applied": False,
        "conversations": 1,
        "curation_candidates": 1,
        "record_files": 2,
    }
    assert _count(index, f"synthesis/{CLAUDE}") == 1
    assert len(list((registry / "records").glob("*.json"))) == 2
    assert (state / "dense-matrix.npz").exists()


def test_erase_removes_every_derived_trace_and_keeps_the_rest(state, capsys, monkeypatch):
    index, registry, _backup, codex = _erasable(state)
    capsys.readouterr()
    monkeypatch.setattr("atrium.cli.archive_path", lambda: MATERIALIZED)
    assert main(["--index", str(index), "erase", "--plan", str(PLAN), "--apply"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["index_rows_removed"] == 4
    assert report["partials_removed"] == 1
    assert _count(index, CLAUDE) == 0
    assert _count(index, f"synthesis/{CLAUDE}") == 0
    assert _query(index, "count_vectors")[0][0] == _count(index, codex)
    assert _count(index, f"synthesis/{codex}") == 1
    remaining = [
        json.loads(p.read_text())["conversation_id"] for p in registry.glob("records*/*.json")
    ]
    assert remaining == [codex]
    assert not (state / "dense-matrix.npz").exists()
    assert not (state / "dense-matrix.npz.partial").exists()
    assert report["curation"] == {
        "files": 0,
        "lines": 3,
        "matrix_rows": 1,
        "proposal_runs": 1,
    }
    assert [p.name for p in (state / "curation" / "proposals").iterdir()] == ["20260102T000000Z"]
    assert (state / "curation" / "quarantine.jsonl").read_text() == ""
    curation = state / "curation"
    assert [json.loads(r)["candidate_id"] for r in (curation / "candidates.jsonl").open()] == [
        "c-kept"
    ]
    assert (curation / "pairs.jsonl").read_text() == ""
    assert (curation / "candidate-ids.jsonl").read_text() == '"c-kept"\n'
    matrix = np.fromfile(curation / "candidates.f32", dtype=np.float32).reshape(-1, 384)
    assert matrix.tolist() == np.arange(384, 2 * 384, dtype=np.float32).reshape(1, 384).tolist()
    main(["--index", str(index), "ingest-synthesis"])
    assert _count(index, f"synthesis/{CLAUDE}") == 0


def test_a_run_that_failed_partway_is_finished_by_running_it_again(state, monkeypatch):
    index, registry, _backup, _codex = _erasable(state)
    monkeypatch.setattr("atrium.cli.archive_path", lambda: MATERIALIZED)

    def broken(*_args):
        raise OSError("disk full")

    monkeypatch.setattr("atrium.erase.finish_erasure.scrub_curation", broken)
    erase = ["--index", str(index), "erase", "--plan", str(PLAN), "--apply"]
    with pytest.raises(OSError, match="disk full"):
        main(erase)
    assert len(list(registry.glob("records*/*.json"))) == 1
    main(["--index", str(index), "ingest-synthesis"])
    assert _count(index, f"synthesis/{CLAUDE}") == 0
    monkeypatch.undo()
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    monkeypatch.setattr("atrium.cli.archive_path", lambda: MATERIALIZED)
    assert main(erase) == 0
    assert (state / "curation" / "quarantine.jsonl").read_text() == ""
    assert len(list(registry.glob("records*/*.json"))) == 1


def test_a_matrix_misaligned_with_its_ids_is_dropped(tmp_path):
    from atrium.erase.scrub_aligned_matrix import scrub_aligned_matrix

    ids, matrix = tmp_path / "ids.jsonl", tmp_path / "m.f32"
    ids.write_text('"a"\n"b"\n', encoding="utf-8")
    np.zeros((1, 384), dtype=np.float32).tofile(matrix)
    assert scrub_aligned_matrix(ids, matrix, {"zzz"}) == (0, [matrix, ids])
    assert not ids.exists()
    assert not matrix.exists()


def test_half_a_matrix_pair_is_dropped(tmp_path):
    from atrium.erase.scrub_aligned_matrix import scrub_aligned_matrix

    matrix = tmp_path / "m.f32"
    np.zeros((2, 384), dtype=np.float32).tofile(matrix)
    assert scrub_aligned_matrix(tmp_path / "ids.jsonl", matrix, {"zzz"}) == (0, [matrix])
    assert not matrix.exists()


def test_erase_leaves_no_erased_text_in_the_index_files(state, monkeypatch):
    """Deleted SQLite rows survive in freed pages, the WAL and FTS segments
    unless the delete overwrites them; the bytes on disk are the test."""
    index, _registry, _backup, _codex = _erasable(state)
    monkeypatch.setattr("atrium.cli.archive_path", lambda: MATERIALIZED)
    assert main(["--index", str(index), "erase", "--plan", str(PLAN), "--apply"]) == 0
    stored = b"".join(
        path.read_bytes() for path in index.parent.glob(index.name + "*") if path.is_file()
    )
    assert b"exits with status 3" not in stored
    assert b"deploy script" not in stored


def test_erase_remembers_the_erased_conversations_after_it_completes(state, monkeypatch):
    from atrium.erase.read_erased import read_erased

    index, _registry, _backup, codex = _erasable(state)
    monkeypatch.setattr("atrium.cli.archive_path", lambda: MATERIALIZED)
    assert main(["--index", str(index), "erase", "--plan", str(PLAN), "--apply"]) == 0
    assert read_erased(state) == {CLAUDE}
    assert main(["--index", str(index), "erase", "--plan", str(PLAN), "--apply"]) == 0
    assert (state / "erased-conversations.txt").read_text() == f"{CLAUDE}\n"
    assert codex not in read_erased(state)


def test_a_writer_is_refused_while_an_erase_holds_the_instance(state, capsys):
    import fcntl

    index, _registry, _backup, _codex = _erasable(state)
    with (state / "erase.lock").open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        capsys.readouterr()
        assert main(["--index", str(index), "ingest-synthesis"]) == 3
        assert "an erase holds the instance" in capsys.readouterr().err
        assert main(["--index", str(index), "status"]) == 0

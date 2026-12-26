"""An erasure survives a crash, an unreadable file and a busy checkpoint."""

import json
import sqlite3
from pathlib import Path

import pytest
from count_records_of import count_records_of as _count
from erasable_instance import erasable_instance as _erasable
from load_test_sql import load_test_sql
from query_index import query_index as _query
from scribe_erased_id import CLAUDE
from scribe_export import EXPORT
from scribe_materialized import MATERIALIZED
from scribe_plan import PLAN

from atrium.cli import main
from atrium.erase.hold_locks import hold_locks
from atrium.erase.pending_erasures import pending_erasures
from atrium.erase.read_erased import read_erased
from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file

STEPS = (
    "remember_erased",
    "erased_record_files",
    "erased_curation_candidates",
    "erased_record_identifiers",
    "drop_dense_matrix",
    "delete_erased_rows",
    "clear_partials",
    "scrub_curation",
)


@pytest.fixture(autouse=True)
def _instance(monkeypatch):
    monkeypatch.setattr("atrium.cli.archive_path", lambda: MATERIALIZED)


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    (tmp_path / "state").mkdir()
    return tmp_path / "state"


def _erase(state, *, plan=True):
    flags = ["--plan", str(PLAN)] if plan else []
    return main(["--index", str(state / "index.sqlite3"), "erase", *flags, "--apply"])


def _snapshot(state):
    """Every file left under the instance, less the database and lock plumbing."""
    return {
        str(path.relative_to(state)): path.read_bytes()
        for path in sorted(state.rglob("*"))
        if path.is_file() and not path.name.startswith("index.sqlite3") and path.suffix != ".lock"
    }


@pytest.mark.parametrize("step", STEPS)
def test_erase_killed_at_any_step_is_finished_without_the_plan(state, monkeypatch, step):
    index = _erasable(state)[0]

    def boom(*args, **kwargs):
        raise RuntimeError("killed")

    with monkeypatch.context() as patched:
        patched.setattr(f"atrium.erase.finish_erasure.{step}", boom)
        with pytest.raises(RuntimeError):
            _erase(state)
    # Once the intent is durable the plan file is not needed again.
    assert _erase(state, plan=step == "remember_erased") == 0
    assert not pending_erasures(state)
    assert _count(index, CLAUDE) == 0
    assert read_erased(state) >= {CLAUDE}
    left = _snapshot(state)
    assert not [name for name, body in left.items() if b"erased fact" in body]
    assert "dense-matrix.npz" not in left


def test_an_unreadable_record_is_an_outstanding_obligation(state, capsys):
    _erasable(state)
    broken = state / "synthesis" / "records" / "broken.json"
    broken.write_text('{"conversation_id": "' + CLAUDE + '", "text', encoding="utf-8")
    assert _erase(state) == 4
    assert str(broken) in capsys.readouterr().out
    assert CLAUDE in set().union(*pending_erasures(state).values())
    broken.unlink()
    assert _erase(state, plan=False) == 0
    assert not pending_erasures(state)


def test_a_scratch_file_of_a_killed_record_write_is_erased(state):
    _erasable(state)
    scratch = state / "synthesis" / "records" / "job.tmp-1-2"
    scratch.write_text('{"conversation_id": "' + CLAUDE, encoding="utf-8")
    assert _erase(state) == 0
    assert not scratch.exists()


def test_a_busy_checkpoint_keeps_the_erasure_pending(state):
    index = _erasable(state)[0]
    reader = sqlite3.connect(index)
    reader.execute("BEGIN")
    reader.execute(load_test_sql("revisions/select_record_ids"), (CLAUDE,)).fetchall()
    try:
        assert _erase(state) == 4
        assert pending_erasures(state)
    finally:
        reader.close()
    assert _erase(state, plan=False) == 0
    assert not pending_erasures(state)


def test_ancestry_is_rechecked_under_the_locks(state, monkeypatch):
    index = _erasable(state)[0]
    before = _count(index, CLAUDE)
    archive = {"path": MATERIALIZED}
    monkeypatch.setattr("atrium.cli.archive_path", lambda: archive["path"])

    def swapped(paths):
        monkeypatch.setattr("atrium.commands.run_erase.archive_generation", lambda path: [])
        return hold_locks(paths)

    monkeypatch.setattr("atrium.commands.run_erase.hold_locks", swapped)
    assert _erase(state) == 1
    assert _count(index, CLAUDE) == before
    assert not pending_erasures(state)


def test_remember_is_refused_while_an_erase_holds_the_instance(state):
    index = _erasable(state)[0]
    with hold_locks([state / "erase.lock"]):
        assert main(["--index", str(index), "remember", "--project", str(state)]) == 3


def test_the_mcp_remember_tool_is_refused_during_an_erase(state):
    pytest.importorskip("mcp")
    from mcp.server.mcpserver.exceptions import ToolError

    from atrium.adapters.atrium_remember import atrium_remember

    with hold_locks([state / "erase.lock"]), pytest.raises(ToolError, match="erase holds"):
        atrium_remember(str(Path(__file__).parent), "title", "summary")


@pytest.mark.parametrize("damage", ["truncated_matrix", "torn_ids", "bad_ledger"])
def test_uncertain_curation_is_discarded_and_reported(state, capsys, damage):
    _erasable(state)
    curation = state / "curation"
    (curation / "pairs.jsonl").write_text('{"left": "c-x", "right": "c-y"}\n', encoding="utf-8")
    (curation / "candidate-ids.jsonl").write_text('"c-erased"\n"c-kept"\n', encoding="utf-8")
    (curation / "candidates.f32").write_bytes(b"\0" * (1536 * 2))
    if damage == "truncated_matrix":
        (curation / "candidates.f32").write_bytes(b"\0" * (1536 * 2 + 4))
    if damage == "torn_ids":
        (curation / "candidate-ids.jsonl").write_text('"c-erased"\n"c-ke', encoding="utf-8")
    if damage == "bad_ledger":
        with (curation / "candidates.jsonl").open("a", encoding="utf-8") as handle:
            handle.write('{"candidate_id": "c-torn", "text": "erased fa')
    capsys.readouterr()
    assert _erase(state) == 0
    report = json.loads(capsys.readouterr().out.splitlines()[0])
    assert {"candidates.f32", "pairs.jsonl"} <= set(report["curation"]["discarded"])
    assert not (curation / "candidates.f32").exists()
    assert not (curation / "pairs.jsonl").exists()


def test_restore_never_brings_back_an_erased_record(state):
    index = _erasable(state)[0]
    record_id = _query(index, "revisions/select_record_ids", CLAUDE)[0][0]
    append_ledger(forget_ledger_file(), [{"event": "forget", "record_id": record_id}])
    assert _erase(state) == 0
    main(["--index", str(index), "forget", "--restore", record_id, "--apply"])
    assert forget_ledger_file().read_text(encoding="utf-8").count('"restore"') == 1
    # Even an archive that still holds the conversation must not revive it.
    main(["--index", str(index), "ingest", str(EXPORT)])
    main(["--index", str(index), "ingest-synthesis"])
    assert _count(index, CLAUDE) == 0
    assert _count(index, f"synthesis/{CLAUDE}") == 0

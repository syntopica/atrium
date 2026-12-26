"""Ingest a scribe pending slice and propagate a scribe erasure plan.

The fixtures are verbatim copies of scribe's ``fixtures/archive-contract/v2/``
(scribe ``1136f5b``): ``pending-slice.jsonl`` holds only the Claude Code
conversation of ``export.jsonl``; ``erasure-plan.json`` is an applied plan that
erases that same conversation; ``materialized-after-erasure.jsonl`` is the
export scribe materializes once that plan is cut over, stamped with the plan's
target generation. Replace them, never edit them.
"""

import json
from pathlib import Path

import pytest
from atrium_state_fixture import atrium_state_fixture  # noqa: F401
from count_records_of import count_records_of as _count
from embed_conversation import embed_conversation as _embed
from erasable_instance import erasable_instance as _erasable
from query_index import query_index as _query
from scribe_codex_id import scribe_codex_id as _codex_id
from scribe_erased_id import CLAUDE
from scribe_export import EXPORT
from scribe_materialized import MATERIALIZED
from scribe_plan import PLAN

from atrium.cli import main
from atrium.erase.read_erasure_plan import read_erasure_plan

FIXTURES = Path(__file__).parent / "fixtures"


SLICE = FIXTURES / "scribe_pending_slice_v2.jsonl"


def test_a_partial_slice_writes_its_conversation_and_touches_nothing_else(state, tmp_path):
    index = state / "index.sqlite3"
    full = tmp_path / "full.jsonl"
    header, body = EXPORT.read_text().split("\n", 1)
    generation = json.loads(SLICE.read_text().splitlines()[0])["generationId"]
    full.write_text(json.dumps({**json.loads(header), "generationId": generation}) + "\n" + body)
    assert main(["--index", str(index), "ingest", str(full)]) == 0
    codex = _codex_id()
    _embed(index, codex)
    before = _query(index, "select_all_records")
    vectors = _query(index, "count_vectors")
    assert main(["--index", str(index), "ingest", "--partial", str(SLICE)]) == 0
    assert _count(index, CLAUDE) == 3
    assert [row for row in _query(index, "select_all_records") if CLAUDE not in row] == [
        row for row in before if CLAUDE not in row
    ]
    assert _query(index, "count_vectors") == vectors


def test_a_partial_slice_cannot_seed_an_empty_index(state):
    index = state / "index.sqlite3"
    assert main(["--index", str(index), "ingest", "--partial", str(SLICE)]) == 5
    assert not index.exists()


TARGET = json.loads(PLAN.read_text(encoding="utf-8"))["toGenerationId"]


def test_the_plan_names_the_erased_conversation_and_its_target_generation():
    plan = read_erasure_plan(PLAN)
    assert plan.conversation_ids == (CLAUDE,)
    assert plan.to_generation_id == TARGET


def test_an_unapplied_plan_is_refused(tmp_path):
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    del plan["toGenerationId"]
    unapplied = tmp_path / "plan.json"
    unapplied.write_text(json.dumps(plan), encoding="utf-8")
    with pytest.raises(ValueError, match="not been applied"):
        read_erasure_plan(unapplied)


def test_scribes_materialized_export_names_the_plans_target():
    from atrium.erase.archive_generation import archive_generation

    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    assert archive_generation(MATERIALIZED) == [TARGET, plan["fromGenerationId"]]
    ids = [json.loads(line)["id"] for line in MATERIALIZED.read_text().splitlines()[1:]]
    assert ids == [_codex_id()]


def _archive_at(state, generation):
    """An export materialized from ``generation``: the manifest names it."""
    lines = EXPORT.read_text(encoding="utf-8").splitlines()
    manifest = json.loads(lines[0])
    if generation:
        manifest["generationId"] = generation
    kept = [line for line in lines[1:] if json.loads(line)["id"] != CLAUDE]
    path = state / f"archive-{generation}.jsonl"
    path.write_text("\n".join([json.dumps(manifest), *kept]) + "\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("generation", [None, "an-older-generation"])
def test_apply_refuses_unless_the_archive_is_at_the_plans_target(state, monkeypatch, generation):
    index, registry, _backup, _codex = _erasable(state)
    monkeypatch.setattr("atrium.cli.archive_path", lambda: _archive_at(state, generation))
    assert main(["--index", str(index), "erase", "--plan", str(PLAN), "--apply"]) == 1
    assert _count(index, CLAUDE) == 3
    assert len(list((registry / "records").glob("*.json"))) == 2


def test_an_index_outside_the_configured_instance_is_refused(state, monkeypatch):
    index, registry, _backup, _codex = _erasable(state)
    other = state / "copy.sqlite3"
    other.write_bytes(index.read_bytes())
    monkeypatch.setattr("atrium.cli.archive_path", lambda: MATERIALIZED)
    assert main(["--index", str(other), "erase", "--plan", str(PLAN), "--apply"]) == 2
    assert len(list((registry / "records").glob("*.json"))) == 2


def test_apply_refuses_while_a_refresh_holds_the_instance(state, monkeypatch):
    import fcntl

    index, registry, _backup, _codex = _erasable(state)
    monkeypatch.setattr("atrium.cli.archive_path", lambda: MATERIALIZED)
    with (state / "refresh.lock").open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        assert main(["--index", str(index), "erase", "--plan", str(PLAN), "--apply"]) == 3
    assert _count(index, CLAUDE) == 3
    assert len(list((registry / "records").glob("*.json"))) == 2


def test_an_archive_that_moved_past_the_target_is_accepted(state, monkeypatch):
    index, _registry, _backup, _codex = _erasable(state)
    later = _archive_at(state, "a-later-generation")
    lines = later.read_text(encoding="utf-8").splitlines()
    manifest = json.loads(lines[0])
    manifest["generationLineage"] = [TARGET]
    later.write_text("\n".join([json.dumps(manifest), *lines[1:]]) + "\n", encoding="utf-8")
    monkeypatch.setattr("atrium.cli.archive_path", lambda: later)
    assert main(["--index", str(index), "erase", "--plan", str(PLAN), "--apply"]) == 0
    assert _count(index, f"synthesis/{CLAUDE}") == 0


def test_erase_is_refused_while_a_writer_holds_the_instance(state, monkeypatch):
    from atrium.erase.hold_writer_gate import hold_writer_gate

    index, registry, _backup, _codex = _erasable(state)
    monkeypatch.setattr("atrium.cli.archive_path", lambda: MATERIALIZED)
    with hold_writer_gate(state):
        assert main(["--index", str(index), "erase", "--plan", str(PLAN), "--apply"]) == 3
    assert _count(index, CLAUDE) == 3
    assert len(list((registry / "records").glob("*.json"))) == 2


def test_a_writer_runs_under_a_refresh_that_holds_its_own_lock(state):
    import fcntl

    index, _registry, _backup, _codex = _erasable(state)
    with (state / "refresh.lock").open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        assert main(["--index", str(index), "ingest-synthesis"]) == 0

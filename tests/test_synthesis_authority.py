"""Only an eligible record may win its episode or suppress another one."""

import pytest
from authority_corpus import LONG, conversation, dump, ingest, ledger, synthesis, write_archive

from atrium.cli import main
from atrium.ingest.record_identity import record_identity
from atrium.synthesize.write_record import write_record


@pytest.fixture
def paths(tmp_path, monkeypatch):
    state = tmp_path / "state"
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    return state, state / "index.sqlite3", tmp_path / "archive.jsonl"


def _id(conversation_id):
    return record_identity(f"synthesis/{conversation_id}", f"{conversation_id}-episode")


def _put(state, record):
    write_record(state / "synthesis", record["job_key"], record)


def _served(index):
    return {row[2]: row[3] for row in dump(index)["records"] if row[4] == "synthesis"}


def test_an_empty_winner_does_not_hide_an_eligible_predecessor(paths):
    state, index, _archive = paths
    _put(state, synthesis("c", "kept", model_requested="claude-sonnet-5"))
    _put(state, synthesis("c", "blank", output={"title": "", "summary": ""}))
    assert main(["ingest-synthesis"]) == 0
    assert _served(index) == {"synthesis/c": "kept-c"}


def test_the_later_job_of_one_recipe_replaces_the_obsolete_one(paths):
    state, index, _archive = paths
    _put(state, synthesis("c", "a-old", synthesized_at="2026-10-01T00:00:00Z"))
    _put(state, synthesis("c", "b-new", synthesized_at="2026-10-02T00:00:00Z"))
    assert main(["ingest-synthesis"]) == 0
    assert _served(index) == {"synthesis/c": "b-new-c"}


def test_a_removed_author_reinstates_the_earlier_one(paths):
    state, index, archive = paths
    target = _id("t")
    write_archive(archive, [conversation("t"), conversation("a1"), conversation("a2")])
    assert ingest(index, archive) == 0
    _put(state, synthesis("t"))
    _put(state, synthesis("a1", supersedes=[target], authored_at="2026-10-02T00:00:00Z"))
    _put(state, synthesis("a2", supersedes=[target], authored_at="2026-10-03T00:00:00Z"))
    assert main(["ingest-synthesis"]) == 0
    assert dump(index)["supersessions"][0][1] == _id("a2")
    ledger("forget", _id("a2"))
    assert main(["ingest-synthesis"]) == 0
    assert dump(index)["supersessions"] == [(target, _id("a1"), "2026-10-02T00:00:00Z")]


def test_an_excluded_author_suppresses_nothing(paths):
    state, index, archive = paths
    auto = conversation("auto", source="codex")
    auto["workspace"] = "/var/folders/ab/xy12z/T/atrium-codex-k3j9"
    write_archive(archive, [auto])
    assert ingest(index, archive) == 0
    _put(state, synthesis("t"))
    _put(state, synthesis("auto", supersedes=[_id("t")]))
    assert main(["ingest-synthesis"]) == 0
    assert dump(index)["supersessions"] == []


def test_an_incremental_index_equals_a_pristine_rebuild(paths, tmp_path, monkeypatch):
    state, index, archive = paths
    ids = ("t", "a1", "a2", "gone", "edit")
    write_archive(archive, [conversation(name) for name in ids])
    assert ingest(index, archive) == 0
    for name in ("t", "gone", "edit"):
        _put(state, synthesis(name))
    _put(state, synthesis("a1", supersedes=[_id("t")], authored_at="2026-10-02T00:00:00Z"))
    _put(state, synthesis("a2", supersedes=[_id("t")], authored_at="2026-10-03T00:00:00Z"))
    assert main(["ingest-synthesis"]) == 0
    # Forget the winning author, restore it, then forget it again.
    for event in ("forget", "restore", "forget"):
        ledger(event, _id("a2"))
        assert main(["ingest-synthesis"]) == 0
    # An edit, a removal, a new job, and a run that stops halfway.
    survivors = [conversation("edit", LONG + " durable corrected")]
    survivors += [conversation(name) for name in ("t", "a1", "a2")]
    write_archive(archive, survivors)
    archive.write_text(archive.read_text() + "{broken\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid JSON"):
        ingest(index, archive)
    write_archive(archive, survivors)
    assert ingest(index, archive) == 0
    _put(state, synthesis("edit", "z-next", synthesized_at="2026-10-05T00:00:00Z"))
    (state / "synthesis" / "records" / "job-gone.json").unlink()
    assert main(["ingest-synthesis"]) == 0
    incremental = dump(index)
    rebuilt = tmp_path / "rebuilt.sqlite3"
    assert ingest(rebuilt, archive) == 0
    assert main(["--index", str(rebuilt), "ingest-synthesis"]) == 0
    assert dump(rebuilt) == incremental
    assert ingest(index, archive) == 0
    assert main(["ingest-synthesis"]) == 0
    assert dump(index) == incremental
